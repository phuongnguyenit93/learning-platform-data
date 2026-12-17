# Truyền thông tin bằng nhiều tín hiệu ngoài màu sắc

> **Trọng tâm bài học:** Chuyển cùng một sự thật đã xác nhận của trò chơi thành nhãn, hình, họa tiết và các tín hiệu tùy chọn, để màu không giữ độc quyền ý nghĩa. **Nguyên tắc cốt lõi:** Kiểm tra thông tin còn dùng được cho từng nhiệm vụ và điều kiện cảm nhận, không đếm số hiệu ứng; hai dấu hiệu thị giác vẫn không thay thế một đường phi thị giác đầy đủ.

## Mục tiêu học tập

- Tách ý nghĩa cần biết khỏi màu, ảnh, âm và rung dùng để thể hiện nó.
- Bổ sung dấu hiệu trực quan không phụ thuộc màu mà không nhầm nó với một đường truyền phi thị giác.
- Mô tả cùng một sự kiện bằng nhãn đã bản địa hóa, biểu tượng có hình dạng rõ, âm báo và lời đọc phù hợp.
- Thiết kế thông báo một lần, trạng thái bền vững và thao tác đọc lại mà không cộng điểm hoặc phát lại sự kiện cũ.
- Xử lý tùy chọn tắt âm/rung, mất khả năng thiết bị và kết quả bất đồng bộ đến muộn.
- Lập ma trận thử nghiệm phân biệt kiểm tra logic, kiểm tra bản dựng và bằng chứng từ người chơi.

Trong một trò chơi làm vườn, trạm kiểm tra hạt giống chuyển từ viền xanh sang viền xám. Người thiết kế biết xanh là sẵn sàng, xám là chưa thể dùng; người chơi không nhất thiết nhận được ý nghĩa đó. Họ có thể không phân biệt được hai màu, đang nhìn một phần khác của màn hình, tắt âm thanh, dùng thiết bị không có mô-tơ rung hoặc đang đọc giao diện qua giọng nói.

Vấn đề không phải là thiếu một hiệu ứng đẹp. Vấn đề là **sự thật của trò chơi đã thay đổi nhưng đường truyền ý nghĩa đến người chơi bị đứt**. Thêm một hình khóa, một câu nêu lý do và một lệnh đọc trạng thái có thể giải quyết những phần khác nhau của vấn đề. Không có phép cộng đơn giản kiểu “ba hiệu ứng bằng ba lần khả năng tiếp cận”.

Bài này xây dựng một quy trình từ ý nghĩa đến các cách biểu đạt, rồi kiểm chứng bằng một mô hình JavaScript tự chứa. Ví dụ chỉ dùng hạt giống, bình nước và điểm số hư cấu. Chương trình không phát âm thanh, không rung thiết bị, không dựng giao diện và không xác nhận một người đã hiểu thông báo.

## 1. Bối cảnh và kiến thức đầu vào

Cần biết object, class, hàm, mảng và kiểm thử cơ bản trong JavaScript; biết rằng gameplay thường có một nguồn trạng thái đáng tin cậy, còn HUD chỉ trình bày dữ liệu từ nguồn đó. Không cần engine hay thiết bị rung để chạy mô hình số ở phần thực hành.

Phạm vi của bài là **thông tin và phản hồi trong game**, không phải chẩn đoán thị giác hay thính giác. Các tùy chọn là lựa chọn của người chơi; không dùng cấu hình âm thanh để suy đoán tình trạng sức khỏe của họ.

## 2. Từ một sự thật đến nhiều cách biểu đạt

### 2.1. Viết câu hỏi người chơi cần trả lời

Đừng bắt đầu bằng “thêm âm ding”. Hãy bắt đầu bằng câu hỏi:

- Đây là trạm nào và nó dùng để làm gì?
- Tôi có thể dùng trạm lúc này không?
- Nếu chưa được, lý do là gì và tôi làm gì tiếp?
- Hành động mới chỉ đang xử lý hay đã thành công?
- Điểm hiện tại đã được xác nhận là bao nhiêu?

Một âm ngắn có thể giúp nhận ra loại sự kiện nhưng thường không trả lời được tất cả câu hỏi trên. Một biểu tượng khóa có thể cho biết không sẵn sàng nhưng không phân biệt “thiếu nước” với “trạm đóng”. Một chuỗi rung dễ nhớ vẫn không thay thế được câu hướng dẫn hoặc con số chính xác.

Từ mỗi câu hỏi, lập hợp đồng thông tin gồm:

1. **Sự thật:** điều được hệ thống gameplay xác nhận.
2. **Đối tượng:** sự thật nói về trạm, hạt hay hành động nào.
3. **Hệ quả:** điều người chơi có thể quyết định từ đó.
4. **Tính bền vững:** cần biết liên tục hay chỉ lúc chuyển trạng thái.
5. **Đường truy cập:** người chơi lấy lại thông tin thế nào nếu bỏ lỡ lần đầu.

Ví dụ: “Bình nước của trạm kiểm tra hạt đang trống; chưa thể kiểm tra; hãy nạp nước” là một hợp đồng tốt hơn “hiện khóa màu đỏ trong một giây”.

### 2.2. Phân biệt ba lớp

| Lớp | Ví dụ của bài | Không nên chứa |
|---|---|---|
| Gameplay | Điểm bằng 1, trạm sẵn sàng, lần xác nhận số 1 | Mã màu, tên tệp âm thanh, thời lượng rung |
| Mô hình ngữ nghĩa | “Đã ghi 1 điểm”, loại trạng thái, lý do, tên thao tác | Quyết định cộng thêm một điểm |
| Bộ thể hiện | Nhãn, đường viền có họa tiết, lời đọc, âm, rung | Luật riêng tự diễn giải thành công |

Nguồn ngữ nghĩa chung không buộc mọi kênh phải giống nhau từng từ. Nó buộc chúng **không mâu thuẫn về sự thật và mục đích**. Âm báo có thể ngắn; lời đọc phải đủ rõ; nhãn lỗi có thể giữ trên màn hình cho đến khi lỗi hết. Cùng một số điểm đã xác nhận phải được dùng ở mọi nơi.

Ví dụ một sự kiện thành công có ID nội bộ `garden-1:1`. ID để chống phát lại trong hợp đồng phần mềm, không phải câu buộc người chơi nghe. Người chơi cần ý nghĩa “hạt đã được kiểm tra, điểm được xác nhận”, không cần biết số thứ tự gói.

### 2.3. Màu vẫn hữu ích, nhưng không giữ độc quyền ý nghĩa

Màu có thể giúp nhận dạng nhanh, phân nhóm hoặc tạo phong cách. Tuy nhiên, thay màu không được là cách duy nhất báo sẵn sàng, lỗi hoặc lựa chọn. Với giao diện Web, phần giải thích SC 1.4.1 của W3C tập trung vào phương tiện trực quan ngoài màu; nó không đồng nghĩa rằng chỉ thêm tên cho công nghệ hỗ trợ là đã giúp người nhìn được nhưng khó phân biệt màu. [W3C: Use of Color](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html)

Áp dụng vào trạm trong bài:

| Trạng thái | Nhãn nhìn thấy | Hình dạng tài nguyên | Họa tiết | Màu bổ sung |
|---|---|---|---|---|
| Sẵn sàng | Sẵn sàng kiểm tra hạt giống | Vòng tròn có dấu xác nhận | Viền liền | Token `station-ready` |
| Đang xử lý | Đang kiểm tra hạt giống | Khung vuông có đồng hồ cát | Vạch chéo | Token `station-checking` |
| Chưa thể dùng | Lý do cụ thể và bước tiếp theo | Khung tám cạnh có khóa | Gạch đan | Token `station-unavailable` |

Các tên hình là ID tài nguyên minh họa. Bài không khẳng định biểu tượng đó phổ quát, đủ tương phản hoặc dễ hiểu với mọi người. Cần thử ở cỡ thật. Họa tiết quá dày còn có thể làm nhãn khó đọc.

## 3. Nhiều dấu hiệu trực quan chưa phải nhiều giác quan

### 3.1. Vẽ hình khóa và viết chữ vẫn là thị giác

Một nhãn, một hình và một vị trí cố định có thể hỗ trợ nhau khi người chơi nhìn được. Chúng không tạo thành đường phi thị giác nếu không được ánh xạ sang phương tiện phù hợp.

XAG 103 phân biệt dấu hiệu ngoài màu với việc bổ sung đường cảm nhận khác. Khi thông tin thị giác quan trọng cần tiếp cận mà không nhìn, cần một cách phi thị giác phù hợp; chỉ đổi hình hoặc vị trí không đủ. Hướng dẫn này cũng nhấn mạnh hạn chế thiết bị của rung. [Xbox: Additional cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues)

Trong bài, đường phi thị giác đầy đủ cho **trạng thái trạm và số điểm** là lời đọc có ngữ nghĩa. Hai âm báo “xong” và “chưa xong” chỉ bổ sung loại sự kiện. Chúng chưa mã hóa tên trạm, lý do thiếu nước hay điểm bằng 17. Mô hình do đó không coi âm báo đơn giản hoặc rung là thay thế hoàn chỉnh cho lời đọc.

### 3.2. Xác định phần thông tin còn lại khi bỏ một kênh

Gọi \(F\) là tập các thông tin cần cho một nhiệm vụ. Mỗi đường thể hiện giữ lại một tập con \(F_i\). Kiểm tra không phải đếm số kênh, mà là hỏi: với điều kiện sử dụng đang xét, hợp của những đường người chơi có thể dùng còn chứa các thông tin cần thiết không?

Ví dụ:

- Tắt âm thanh nhưng nhìn được: nhãn, số và hình có thể giữ đủ ý nghĩa cho nhiệm vụ trong ví dụ.
- Không dùng thông tin hình ảnh nhưng bật lời đọc: có thể đọc tên, trạng thái, lý do và điểm; vẫn phải kiểm tra khả năng điều hướng đến thao tác.
- Không nhìn, tắt lời đọc, chỉ còn rung: thiếu lý do và con số chính xác; không được đánh dấu “đã có phương án tương đương”.
- Không có rung nhưng vẫn có nhãn và lời đọc: không mất thông tin của ví dụ; chỉ mất một phương tiện bổ sung.
- Không nhìn và không dùng được âm thanh: mô hình này chưa có đường đầy đủ. Cần giải pháp phù hợp khác và kiểm chứng thực tế, không đổi nhãn kiểm tra thành “đạt”.

Đây là phân tích **theo nhiệm vụ**, không gán một cấu hình cố định cho một nhóm người. Một người có thể dùng nhiều kênh ở những thời điểm khác nhau.

### 3.3. Không biến biểu tượng thành câu đố mới

Để người chơi biết hình tám cạnh có khóa nghĩa là gì:

- Đặt nhãn giải thích cạnh nó.
- Dùng cùng biểu tượng cho cùng ý nghĩa trong toàn trò chơi.
- Không dùng cùng một hình cho “khóa”, “bận” và “không có mạng” nếu chúng cần hành động khác nhau.
- Cho phép mở phần giải thích hoặc đọc lại.
- Tên truy cập mô tả chức năng và trạng thái, không chỉ tên hình.

“Trạm kiểm tra hạt, bình nước trống, nạp nước để tiếp tục” hữu ích hơn “biểu tượng hình khóa”. Cũng không nên dùng một ký tự Unicode trang trí rồi giả định giọng đọc tên ký tự chính là tên điều khiển.

## 4. Tên, vị trí, hướng và chỉ dẫn thao tác

Một hướng dẫn như “đến hình xanh bên phải rồi bấm nút tròn” kết hợp ba thuộc tính cảm giác nhưng vẫn thiếu tên và chức năng. Khi bố cục đổi, màn hình hẹp hoặc thiết bị dùng nút khác, chỉ dẫn dễ hỏng.

Với nội dung Web, SC 1.3.3 giải thích việc không dựa hoàn toàn vào đặc tính cảm giác trong hướng dẫn thao tác. [W3C: Sensory Characteristics](https://www.w3.org/WAI/WCAG22/Understanding/sensory-characteristics.html)

Dạng phù hợp hơn trong trò chơi:

> Chọn **Trạm kiểm tra hạt**. Dùng thao tác **Tương tác** để bắt đầu. Nếu bình nước trống, chọn **Nạp nước** trước.

Tên thao tác “Tương tác” là khái niệm gameplay. Lớp nhập liệu có thể đổi lời nhắc theo sơ đồ phím hiện tại. Không viết cứng “nhấn E” nếu người chơi đã đổi thao tác sang nút khác. Hình nút có thể đi kèm tên thao tác; không thay tên thao tác.

Vị trí vẫn có ích khi nó là thông tin bổ sung: “Trạm kiểm tra hạt ở phía đông nhà kính” có thể giúp định hướng. Nếu hướng là thông tin thiết yếu, bản phi thị giác cần giữ được quan hệ đó thông qua một phương tiện đã thiết kế và kiểm chứng; mô hình trong bài chỉ đọc trạng thái trạm, không giải quyết định hướng không gian hay chơi toàn bộ trò chơi không nhìn.

Cần tách hai khái niệm:

- **Tên truy cập:** điều khiển là gì.
- **Hướng dẫn sử dụng:** làm gì với nó và kết quả mong đợi.

Tên quá dài làm di chuyển focus mệt; hướng dẫn dài nên có nơi đọc riêng. Trạng thái thay đổi như thiếu nước phải được cập nhật ở nơi phù hợp, không bị đóng băng vào một chuỗi tên cũ.

## 5. Kiến trúc ngữ nghĩa và vòng đời phản hồi

### 5.1. Trạng thái bền vững, sự kiện một lần và lịch sử

Một trạng thái bền vững như “bình nước trống” cần còn truy cập được sau khi hiệu ứng ngắn kết thúc. Một lần cộng điểm đã xác nhận có thể phát một thông báo ngắn. Lịch sử gần đây hoặc màn hình trạng thái giúp xem lại mà không bắt hệ thống tự phát lại tất cả hiệu ứng.

Trong ca này:

- **Snapshot:** điểm, trạng thái trạm và lý do.
- **Notice:** lần thành công hoặc từ chối mới.
- **Đọc lại:** mô tả snapshot hiện tại; không cộng điểm, không rung, không phát âm ding cũ.
- **Gắn lại HUD:** lấy snapshot và mốc sự kiện hiện tại; không phát lại lịch sử đã bỏ qua.

Nếu HUD đóng lúc điểm từ 0 lên 3, khi mở lại nó hiển thị 3, không chạy ba lần hàm “cộng điểm”. Nếu cần lịch sử có thể xem lại, đó là một giao diện dữ liệu riêng, không phải việc giả lập lại gameplay.

### 5.2. Một luồng minh họa

```mermaid
flowchart TD
    A["Gameplay xác nhận trạng thái"] --> B["Kiểm tra epoch và revision"]
    B --> C{"Snapshot hợp lệ?"}
    C -- "Không" --> D["Giữ bản cũ, yêu cầu đồng bộ lại"]
    C -- "Có" --> E["Mô hình ý nghĩa đã bản địa hóa"]
    E --> F["Nhãn, hình và họa tiết không chỉ màu"]
    E --> G["Trạng thái có thể đọc lại"]
    E --> H{"Có notice mới hợp lệ?"}
    H -- "Không" --> I["Không phát lại hiệu ứng"]
    H -- "Có" --> J["Lập kế hoạch thông báo"]
    J --> K["Lời đọc khi được bật và hỗ trợ"]
    J --> L["Âm báo tùy chọn"]
    J --> M["Rung tùy chọn"]
    K --> N["Kiểm tra token trước khi gửi"]
    L --> N
    M --> N
    G --> O["Kiểm tra đường thông tin cho nhiệm vụ"]
    O --> P{"Thiếu đường thiết yếu?"}
    P -- "Có" --> Q["Báo giới hạn và cấu hình phương án khác"]
    P -- "Không" --> R["Thử trên bản dựng và với người chơi"]
```

Nhánh cuối không phải chứng nhận. Kiểm tra mô hình chỉ biết rằng phần mềm có yêu cầu một đường thể hiện; nó không biết cỡ chữ thực, phát âm thực, độ ồn, cảm giác rung hay người chơi có hiểu không.

### 5.3. ID và phiên bản có nghĩa khác nhau

Trong ví dụ:

- `epoch`: phiên ngữ cảnh của nhà kính.
- `revision`: phiên bản snapshot trong phiên.
- `noticeSeq`: số thứ tự notice đã xác nhận.
- `binding`: lần giao diện gắn vào snapshot.
- `policy`: lần thay đổi tùy chọn hoặc khả năng thiết bị.

Không dùng cùng một bộ đếm cho tất cả. Callback cũ có thể mang đúng số điểm nhưng thuộc giao diện đã đóng. Một yêu cầu rung có thể thuộc snapshot hiện tại nhưng người chơi vừa tắt rung. Token cần kiểm tra cả ngữ cảnh và chính sách chứ không chỉ event ID.

## 6. Thiết kế âm báo, lời đọc và rung không gây nhiễu

### 6.1. Âm báo không phải lời đọc

Âm ngắn giúp nhận ra “đã xong” hoặc “chưa được”. Lời đọc có thể truyền lý do và số. Cần tránh một bên nói thành công khi bên kia vẫn hiển thị chờ.

Với lời đọc, phân tách:

- Thông báo thay đổi mới.
- Tên và trạng thái điều khiển khi focus.
- Thao tác đọc lại trạng thái hiện tại.
- Lời thoại trong nội dung game.

XAG 106 thảo luận thông tin UI được đọc và việc tránh lặp quá nhiều nội dung; bài dùng nó để đặt câu hỏi thiết kế, không tuyên bố chỉ một hàm `speak()` đã đáp ứng toàn bộ hướng dẫn. [Xbox: Screen narration](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-106-screen-narration)

Không nên đọc số điểm 60 lần mỗi giây. Chỉ thông báo khi có thay đổi có nghĩa, cho đọc lại giá trị chính xác khi cần và duy trì đường truy cập đến trạng thái hiện tại. Khi một hướng dẫn thiết yếu cần nghe lâu, trò chơi phải cho đủ thời gian hoặc cách tạm dừng/xem lại phù hợp.

### 6.2. Không bật hai hệ thống đọc trùng nhau

Một bản Web có thể dùng cây truy cập và trình đọc màn hình; một bản engine có thể dùng hệ thống kể đọc riêng. Nếu cả hai cùng đọc cùng một câu, người chơi có thể nghe chồng hoặc nghe hai lần.

Tại điểm tích hợp cần quyết định:

1. Nguồn nào chịu trách nhiệm cho thông báo này?
2. Khi người chơi chuyển focus, có hủy nội dung cũ không?
3. Nếu lời đọc bị hoãn, còn đúng ngữ cảnh không?
4. Người chơi có cách đọc lại mà không phát hiệu ứng khác không?
5. Có thể tắt âm hiệu ứng mà không vô tình tắt lời đọc cần dùng không?

Tên tùy chọn cần rõ. “Tắt tiếng” có thể nghĩa toàn bộ đầu ra, còn “Âm hiệu ứng” chỉ một nhóm. Đừng âm thầm ghi đè lựa chọn của người chơi để làm cho một phép kiểm tra độ bao phủ chuyển sang đạt.

### 6.3. Rung là bổ sung và có thể tắt

Haptics có thể giúp xác nhận thao tác nhưng không phải thiết bị nào cũng hỗ trợ; người chơi cũng có thể không muốn dùng. XAG 110 đề cập quyền tắt, điều chỉnh cường độ và không để rung là đường duy nhất cho thông tin quan trọng. [Xbox: Haptic feedback](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-110-haptic-feedback)

Các giá trị `[70, 50, 70]` trong ví dụ là mô tả minh họa bằng mili giây: bật, nghỉ, bật. Chúng không phải thông số bảo đảm tương đương trên mọi tay cầm và không phải khuyến nghị sức khỏe. Backend thực phải dịch sang API thiết bị, kiểm tra hỗ trợ và tôn trọng lựa chọn ngay khi người chơi thay đổi.

Không thêm nhấp nháy hoặc rung camera để “bù” khi tắt rung tay cầm. Một lựa chọn giảm kích thích không có nghĩa người chơi muốn một kích thích khác mạnh hơn.

### 6.4. Độ ưu tiên và lượng thông tin

Không cần mọi hiệu ứng cho mọi khung hình. Một cách phân nhóm:

| Loại | Phương án bền vững | Phản hồi ngắn | Rủi ro cần kiểm tra |
|---|---|---|---|
| Trạm đang xử lý | Nhãn trạng thái và đọc lại | Có thể không phát âm mỗi tick | Bị nhầm là đã thành công |
| Điểm đã xác nhận | Bộ đếm chính xác | Nhãn xác nhận, lời đọc/âm/rung tùy chọn | Phát trùng khi HUD mở lại |
| Chưa đủ nước | Lý do và bước khắc phục còn truy cập được | Thông báo một lần khi thao tác bị từ chối | Toast biến mất làm mất đường tiếp tục |
| Thay thiết lập | Giá trị mới trong menu | Xác nhận phù hợp | Callback dùng thiết lập cũ |
| Lỗi tích hợp đầu ra | Hướng dẫn khả dụng ở mức hệ thống | Không giả báo thành công | Kênh bị mất nhưng cấu hình vẫn ghi “hỗ trợ” |

Một hàng đợi ưu tiên có thể cần trong sản phẩm, nhưng nó không nằm trong mô hình code dưới đây. Nếu thêm hàng đợi, phải giới hạn dung lượng, mô tả chính sách gộp/bỏ, hủy theo phiên và bảo đảm thông tin quan trọng có đường đọc lại. Đếm lời đọc đã yêu cầu không phải đếm lời đọc đã được hiểu.

## 7. Sản phẩm mẫu: trạm kiểm tra hạt giống

### 7.1. Dữ kiện tự chứa

Nhà kính `garden-1` có một trạm. Điểm bắt đầu bằng 0, trạm sẵn sàng. Một kiểm tra hợp lệ cho đúng 1 điểm. Các mã trạng thái là:

- `ready`: có thể bắt đầu kiểm tra.
- `checking`: đang xử lý, chưa kết luận thành công.
- `unavailable`: chưa dùng được; lý do là `no-water` hoặc `station-closed`.

Mỗi snapshot có `epoch`, `revision`, `noticeSeq`, `score`, `phase`, `reason`. Để bài gọn, trong một revision chỉ có tối đa một notice. Các cập nhật không có notice không đổi điểm. Lần ghi điểm có notice `scored`, `delta=1`; lần từ chối có `blocked`, `delta=0`. Đây là hợp đồng của ví dụ, không phải khuôn bắt buộc cho mọi game.

| Bước | Revision | NoticeSeq | Điểm | Trạng thái | Notice |
|---|---:|---:|---:|---|---|
| Gắn giao diện ban đầu | 0 | 0 | 0 | ready | Không |
| Bắt đầu kiểm tra | 1 | 0 | 0 | checking | Không |
| Kết quả đã xác nhận | 2 | 1 | 1 | ready | scored |
| Giao lại cùng kết quả | 2 | 1 | 1 | ready | Cùng notice cũ |
| Thử khi hết nước | 3 | 2 | 1 | unavailable/no-water | blocked |
| Mở lại HUD | 3 | 2 | 1 | unavailable/no-water | Chỉ lấy baseline |

Đầu ra cần có:

- Điểm luôn được chiếu từ snapshot, không tăng từ hiệu ứng.
- Khi đang kiểm tra, nhãn không nói “đã ghi điểm”.
- Notice số 1 có văn bản “Đã ghi 1 điểm — hạt giống đã được kiểm tra”.
- Giao trùng không phát lại âm, rung hoặc lời thông báo.
- Trạng thái thiếu nước có nhãn lý do và câu nêu bước tiếp theo.
- Gắn lại HUD đọc được trạng thái nhưng không phát lại notice cũ.
- Tắt rung vô hiệu hóa kế hoạch rung và cả callback cũ đang chờ.
- Nếu cấu hình yêu cầu không dùng hình ảnh mà không có lời đọc đầy đủ, phép kiểm tra cấu trúc báo thiếu đường thông tin.

### 7.2. Những quyết định thiết kế có chủ đích

**Dùng snapshot đầy đủ cho thông tin hiện tại.** Người chơi mở HUD muộn vẫn thấy điểm đúng. Việc tải lại giao diện không làm thay đổi gameplay.

**Dùng notice cho chuyển tiếp mới.** Notice có danh tính ổn định trong phiên, tách khỏi việc nhãn cần được vẽ lại nhiều lần.

**Giữ nhãn và tên truy cập từ cùng một mô hình ý nghĩa.** Đổi ngôn ngữ hoặc đổi trạng thái không buộc bốn backend tự suy luận lý do.

**Không dùng âm hoặc rung ngắn thay thế toàn bộ trạng thái.** Trong ví dụ này hai mẫu âm không mang đủ thông tin. Phép kiểm tra không gọi chúng là đường phi thị giác đầy đủ.

**Đọc lại không tái diễn hành động.** Thao tác này chỉ tạo yêu cầu đọc mô tả hiện tại; nó không xác nhận một lần ghi điểm mới.

**Kiểm tra token ngay trước đầu ra.** Tùy chọn, binding hoặc revision thay đổi khiến kết quả cũ không còn được gửi. Quy tắc này ưu tiên không phát thông tin lỗi thời; nó có thể bỏ một hiệu ứng ngắn chưa gửi, vì vậy trạng thái bền vững là cần thiết.

### 7.3. Nhánh ngoại lệ

Nếu notice nhảy từ 1 lên 5, mô hình không giả đoán ba sự kiện còn thiếu. Nó yêu cầu baseline mới. Việc lấy baseline không tự phát lại lịch sử; nếu sản phẩm cần xem lại, thêm màn hình lịch sử độc lập.

Nếu cùng revision nhưng điểm khác nhau, đó là xung đột dữ liệu, không phải một hiệu ứng hợp lệ. Giữ trạng thái cũ và báo lỗi tích hợp ở lớp gọi.

Nếu thiết bị không có rung, kênh này không được lập kế hoạch. Nếu thiếu narration trong cấu hình cần thông tin phi thị giác, báo giới hạn. Cách báo giới hạn cũng phải tiếp cận được từ bộ khởi động/cài đặt; không dùng một popup chỉ nhìn thấy để giải quyết việc không nhìn thấy.

Nếu người chơi tắt mọi đầu ra mà vẫn muốn tiếp tục, không tự bật lại. Giải thích những thông tin nào chưa có đường tương đương và cung cấp lựa chọn phù hợp. Bài chỉ mô hình hóa cờ kiểm tra; không thiết kế một chính sách ép buộc cho mọi trò chơi.

## 8. Chương trình tự chứa: lập kế hoạch tín hiệu, không phát thiết bị

Sao chép toàn bộ đoạn dưới vào `semantic-cues.cjs`, chạy bằng Node.js hiện đại có `node:assert/strict` và `Intl.NumberFormat` cho `vi`/`en`:

```text
node semantic-cues.cjs
```

Không cần package ngoài. Trong môi trường khác, xác nhận dữ liệu locale trước khi dùng kết quả định dạng làm chuẩn. Hàm `record` từ chối field lạ và giá trị không hợp lệ; nó phục vụ hợp đồng ví dụ, không phải trình kiểm tra mọi dạng dữ liệu trong sản phẩm.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
function check(value, message) {
  assert.ok(value, message);
  checks++;
}
function same(a, b) {
  assert.deepEqual(a, b);
  checks++;
}
function rejects(fn) {
  assert.throws(fn);
  checks++;
}
const phases = ["ready", "checking", "unavailable"];
const reasons = ["no-water", "station-closed"];
const prefsKeys = ["locale", "narration", "sound", "haptics", "hapticGain"];
const capKeys = ["visual", "narration", "sound", "haptics"];
function record(value, keys) {
  if (!value || Object.getPrototypeOf(value) !== Object.prototype)
    throw Error("expected plain record");
  sameKeys(value, keys);
}
function sameKeys(value, keys) {
  const actual = Object.keys(value).sort();
  const expected = [...keys].sort();
  if (JSON.stringify(actual) !== JSON.stringify(expected))
    throw Error("unexpected fields");
}
function integer(value, min = 0) {
  if (!Number.isSafeInteger(value) || value < min)
    throw Error("expected safe integer");
}
function freeze(value) {
  if (value && typeof value === "object") {
    for (const child of Object.values(value)) freeze(child);
    Object.freeze(value);
  }
  return value;
}
function copy(value) {
  return JSON.parse(JSON.stringify(value));
}
function validateSnapshot(s) {
  record(s, ["epoch", "revision", "noticeSeq", "score", "phase", "reason"]);
  if (typeof s.epoch !== "string" ||
      !/^[a-z0-9-]{1,40}$/.test(s.epoch)) throw Error("bad epoch");
  integer(s.revision); integer(s.noticeSeq); integer(s.score);
  if (!phases.includes(s.phase)) throw Error("bad phase");
  if (s.phase === "unavailable" ? !reasons.includes(s.reason) :
      s.reason !== null) throw Error("phase/reason mismatch");
}
function validatePrefs(p) {
  record(p, prefsKeys);
  if (!["vi", "en"].includes(p.locale)) throw Error("bad locale");
  for (const key of ["narration", "sound", "haptics"])
    if (typeof p[key] !== "boolean") throw Error("bad preference");
  if (!Number.isFinite(p.hapticGain) ||
      p.hapticGain < 0 || p.hapticGain > 1) throw Error("bad gain");
}
function validateCaps(c) {
  record(c, capKeys);
  for (const key of capKeys)
    if (typeof c[key] !== "boolean") throw Error("bad capability");
}
function validatePacket(packet) {
  record(packet, ["state", "notice"]);
  validateSnapshot(packet.state);
  const {state: s, notice: n} = packet;
  if (n === null) return;
  record(n, ["epoch", "seq", "revision", "kind", "delta"]);
  integer(n.seq, 1); integer(n.revision);
  if (n.epoch !== s.epoch || n.seq !== s.noticeSeq ||
      n.revision !== s.revision) throw Error("notice/state mismatch");
  if (n.kind === "scored") {
    if (n.delta !== 1 || s.phase !== "ready")
      throw Error("bad scored notice");
  } else if (n.kind === "blocked") {
    if (n.delta !== 0 || s.phase !== "unavailable")
      throw Error("bad blocked notice");
  } else throw Error("unknown notice");
}
const catalog = freeze({
  vi: {
    ready: "Sẵn sàng kiểm tra hạt giống",
    checking: "Đang kiểm tra hạt giống",
    "no-water": "Chưa thể kiểm tra: bình nước trống. Hãy nạp nước.",
    "station-closed": "Trạm đang đóng. Hãy chọn trạm khác.",
    score: n => "Điểm đã xác nhận: " + n,
    scored: "Đã ghi 1 điểm — hạt giống đã được kiểm tra",
    blocked: "Chưa thực hiện được",
    inspect: "Đọc lại trạng thái trạm"
  },
  en: {
    ready: "Ready to check a seed",
    checking: "Checking the seed",
    "no-water": "Cannot check: water tank is empty. Refill it.",
    "station-closed": "Station closed. Choose another station.",
    score: n => "Confirmed score: " + n,
    scored: "1 point confirmed — the seed has been checked",
    blocked: "Action not completed",
    inspect: "Read station status"
  }
});
function semantic(s, locale) {
  const t = catalog[locale];
  const phaseText = s.phase === "unavailable" ? t[s.reason] : t[s.phase];
  const number = new Intl.NumberFormat(locale).format(s.score);
  const shape = {
    ready: "circle-check",
    checking: "square-hourglass",
    unavailable: "octagon-lock"
  }[s.phase];
  const pattern = {
    ready: "solid-outline",
    checking: "diagonal-lines",
    unavailable: "crosshatch"
  }[s.phase];
  // Asset IDs, not Unicode glyphs used as accessible names.
  return freeze({
    phase: s.phase,
    phaseText,
    scoreText: t.score(number),
    shape,
    pattern,
    colorToken: "station-" + s.phase,
    inspectLabel: t.inspect,
    summary: phaseText + ". " + t.score(number) + "."
  });
}
function coverage(plan, need) {
  record(need, ["nonvisual", "silent"]);
  if (typeof need.nonvisual !== "boolean" ||
      typeof need.silent !== "boolean") throw Error("bad need");
  const issues = [];
  if (need.nonvisual && need.silent)
    issues.push("combined-nonvisual-silent-route-not-modeled");
  if (!plan.visual && !plan.canNarrateCurrent)
    issues.push("no-complete-current-state-route");
  if (need.nonvisual && !plan.canNarrateCurrent)
    issues.push("nonvisual-current-state");
  if (need.silent && !plan.visual)
    issues.push("silent-current-state");
  return freeze({canStart: issues.length === 0, issues});
}
class CueBridge {
  constructor(preferences, capabilities) {
    validatePrefs(preferences); validateCaps(capabilities);
    this.prefs = freeze(copy(preferences));
    this.caps = freeze(copy(capabilities));
    this.state = null;
    this.binding = 0;
    this.policy = 0;
  }
  bind(snapshot) {
    validateSnapshot(snapshot);
    this.state = freeze(copy(snapshot));
    this.binding++;
    // Hydration projects current state; it never replays old one-shots.
    return this.output(null);
  }
  setPolicy(preferences, capabilities = this.caps) {
    validatePrefs(preferences); validateCaps(capabilities);
    this.prefs = freeze(copy(preferences));
    this.caps = freeze(copy(capabilities));
    this.policy++;
    return this.state ? this.output(null) : null;
  }
  token() {
    if (!this.state) throw Error("not bound");
    return freeze({
      binding: this.binding, policy: this.policy,
      epoch: this.state.epoch, revision: this.state.revision
    });
  }
  isCurrent(token) {
    if (!token || !this.state) return false;
    return token.binding === this.binding &&
      token.policy === this.policy &&
      token.epoch === this.state.epoch &&
      token.revision === this.state.revision;
  }
  dispatchIfCurrent(token, send) {
    // send must be synchronous. Async work rechecks after each await.
    if (!this.isCurrent(token)) return false;
    send();
    return true;
  }
  apply(packet) {
    validatePacket(packet);
    if (!this.state) throw Error("bind first");
    const s = packet.state, n = packet.notice, old = this.state;
    if (s.epoch !== old.epoch) return freeze({kind: "foreign"});
    if (s.revision < old.revision) return freeze({kind: "stale"});
    if (s.revision === old.revision) {
      if (!["epoch", "revision", "noticeSeq", "score", "phase", "reason"]
          .every(key => s[key] === old[key]))
        throw Error("conflicting same revision");
      return freeze({kind: "duplicate"});
    }
    if (s.noticeSeq < old.noticeSeq) throw Error("sequence regressed");
    if (s.noticeSeq > old.noticeSeq + 1)
      return freeze({kind: "needs-baseline"});
    if (s.noticeSeq === old.noticeSeq) {
      if (n !== null || s.score !== old.score)
        throw Error("state-only update changed notice/score");
    } else {
      if (n === null) return freeze({kind: "needs-baseline"});
      const expectedScore = old.score + n.delta;
      if (!Number.isSafeInteger(expectedScore) || s.score !== expectedScore)
        throw Error("score transition mismatch");
    }
    this.state = freeze(copy(s));
    return freeze({kind: "applied", ...this.output(n)});
  }
  output(notice) {
    const {prefs: p, caps: c, state: s} = this;
    const model = semantic(s, p.locale);
    const t = catalog[p.locale];
    const canNarrateCurrent = p.narration && c.narration;
    const noticeText = notice === null ? null :
      notice.kind === "scored" ? t.scored :
      t.blocked + ". " + model.phaseText;
    // This is an output plan, not a claim that a person perceived it.
    const plan = freeze({
      model,
      visual: c.visual ? {
        label: model.phaseText, shape: model.shape, pattern: model.pattern,
        colorToken: model.colorToken, score: model.scoreText,
        notice: noticeText, inspectLabel: model.inspectLabel
      } : null,
      canNarrateCurrent,
      narration: canNarrateCurrent && noticeText !== null ? {
        text: noticeText + ". " + model.scoreText + ".",
        politeness: "polite",
        identity: s.epoch + ":" + notice.seq
      } : null,
      sound: p.sound && c.sound && notice !== null ? {
        asset: notice.kind === "scored" ? "seed-confirmed" : "seed-unavailable",
        gain: 0.25
      } : null,
      haptic: p.haptics && c.haptics && p.hapticGain > 0 && notice !== null ? {
        pattern: notice.kind === "scored" ? [70, 50, 70] : [140],
        gain: p.hapticGain
      } : null
    });
    return freeze({token: this.token(), plan});
  }
  readCurrent() {
    if (!this.state) throw Error("not bound");
    const model = semantic(this.state, this.prefs.locale);
    return freeze({
      token: this.token(),
      text: this.prefs.narration && this.caps.narration ? model.summary : null
    });
  }
}
const P = {locale: "vi", narration: true, sound: true,
  haptics: true, hapticGain: 0.4};
const C = {visual: true, narration: true, sound: true, haptics: true};
const S0 = {epoch: "garden-1", revision: 0, noticeSeq: 0,
  score: 0, phase: "ready", reason: null};
function state(revision, noticeSeq, score, phase = "ready", reason = null) {
  return {epoch: "garden-1", revision, noticeSeq, score, phase, reason};
}
function packet(s, kind = null) {
  return {state: s, notice: kind === null ? null : {
    epoch: s.epoch, seq: s.noticeSeq, revision: s.revision,
    kind, delta: kind === "scored" ? 1 : 0
  }};
}
const bridge = new CueBridge(P, C);
const initial = bridge.bind(S0);
same(initial.plan.narration, null);
same(initial.plan.sound, null);
same(initial.plan.haptic, null);
const checking = bridge.apply(packet(state(1, 0, 0, "checking")));
same(checking.kind, "applied");
same(checking.plan.model.scoreText, "Điểm đã xác nhận: 0");
same(checking.plan.narration, null);
const confirmedPacket = packet(state(2, 1, 1), "scored");
const confirmed = bridge.apply(confirmedPacket);
same(confirmed.plan.visual.notice,
  "Đã ghi 1 điểm — hạt giống đã được kiểm tra");
same(confirmed.plan.narration.identity, "garden-1:1");
same(confirmed.plan.haptic.gain, 0.4);
same(bridge.apply(confirmedPacket).kind, "duplicate");
same(bridge.apply(packet(S0)).kind, "stale");
const reread = bridge.readCurrent();
check(reread.text.includes("Điểm đã xác nhận: 1"));
const oldToken = confirmed.token;
const policyChanged = bridge.setPolicy({...P, haptics: false, sound: false});
check(!bridge.isCurrent(oldToken));
same(policyChanged.plan.haptic, null);
same(policyChanged.plan.sound, null);
let sent = 0;
check(!bridge.dispatchIfCurrent(oldToken, () => sent++));
same(sent, 0);
check(bridge.dispatchIfCurrent(policyChanged.token, () => sent++));
same(sent, 1);
const baseline = bridge.bind(state(2, 1, 1));
same(baseline.plan.narration, null);
same(baseline.plan.visual.notice, null);
check(bridge.readCurrent().text.includes("1"));
const beforeGap = copy(bridge.state);
same(bridge.apply(packet(state(8, 5, 5), "scored")).kind, "needs-baseline");
same(bridge.state, beforeGap);
const bad = packet(state(3, 2, 20), "scored");
rejects(() => bridge.apply(bad));
same(bridge.state, beforeGap);
rejects(() => bridge.apply(packet(state(2, 1, 99))));
same(bridge.state, beforeGap);
const blocked = bridge.apply(packet(
  state(3, 2, 1, "unavailable", "no-water"), "blocked"));
check(blocked.plan.visual.label.includes("Hãy nạp nước"));
same(blocked.plan.visual.shape, "octagon-lock");
same(blocked.plan.visual.pattern, "crosshatch");
same(blocked.plan.sound, null);
same(blocked.plan.haptic, null);
check(blocked.plan.narration.text.includes("Hãy nạp nước"));
const foreign = packet({...state(4, 3, 2), epoch: "garden-2"}, "scored");
same(bridge.apply(foreign).kind, "foreign");
same(bridge.state.revision, 3);
const afterForeignBind = bridge.bind({...S0, epoch: "garden-2"});
same(afterForeignBind.plan.sound, null);
check(!bridge.isCurrent(blocked.token));
const mutableInput = {...S0};
const immutableBridge = new CueBridge(P, C);
immutableBridge.bind(mutableInput);
mutableInput.score = 900;
same(immutableBridge.state.score, 0);
check(Object.isFrozen(immutableBridge.state));
check(Object.isFrozen(immutableBridge.output(null).plan.model));
rejects(() => new CueBridge({...P, hapticGain: NaN}, C));
rejects(() => new CueBridge({...P, hapticGain: 1.01}, C));
rejects(() => new CueBridge({...P, narration: "yes"}, C));
rejects(() => new CueBridge({...P, locale: "xx"}, C));
rejects(() => new CueBridge(P, {...C, visual: 1}));
rejects(() => immutableBridge.bind({...S0, phase: "unavailable"}));
rejects(() => immutableBridge.bind({...S0, score: -1}));
rejects(() => immutableBridge.bind({...S0, revision: Infinity}));
rejects(() => immutableBridge.apply({state: S0, notice: null, extra: 1}));
const noSpeech = new CueBridge({...P, narration: false}, C);
const noSpeechPlan = noSpeech.bind(S0).plan;
same(coverage(noSpeechPlan, {nonvisual: true, silent: false}).canStart, false);
same(coverage(noSpeechPlan, {nonvisual: false, silent: true}).canStart, true);
const noVisual = new CueBridge(P, {...C, visual: false});
same(coverage(noVisual.bind(S0).plan, {nonvisual: true, silent: true}).canStart, false);
same(coverage(noVisual.output(null).plan,
  {nonvisual: true, silent: false}).canStart, true);
const nothing = new CueBridge({...P, narration: false},
  {...C, visual: false});
check(!coverage(nothing.bind(S0).plan,
  {nonvisual: false, silent: false}).canStart);
for (const locale of ["vi", "en"]) {
  for (let mask = 0; mask < 16; mask++) {
    const caps = Object.fromEntries(capKeys.map((k, i) => [k, !!(mask & (1 << i))]));
    for (let switches = 0; switches < 8; switches++) {
      const prefs = {...P, locale, narration: !!(switches & 1),
        sound: !!(switches & 2), haptics: !!(switches & 4)};
      const x = new CueBridge(prefs, caps);
      x.bind(S0);
      const out = x.apply(confirmedPacket).plan;
      same(!!out.visual, caps.visual);
      same(!!out.narration, prefs.narration && caps.narration);
      same(!!out.sound, prefs.sound && caps.sound);
      same(!!out.haptic, prefs.haptics && caps.haptics);
      check(out.model.phaseText.length > 0);
      check(out.model.shape.length > 0 && out.model.pattern.length > 0);
      same(x.apply(confirmedPacket).kind, "duplicate");
      const h = x.bind(state(2, 1, 1)).plan;
      same([h.narration, h.sound, h.haptic], [null, null, null]);
    }
  }
}
const longRun = new CueBridge(P, C);
longRun.bind(S0);
for (let i = 1; i <= 300; i++) {
  const r = longRun.apply(packet(state(i, i, i), "scored"));
  same(r.kind, "applied");
  same(r.plan.narration.identity, "garden-1:" + i);
  same(longRun.apply(packet(state(i, i, i), "scored")).kind, "duplicate");
}
same(longRun.state.noticeSeq, 300);
same(longRun.state.score, 300);
const reversed = Object.fromEntries(Object.entries(longRun.state).reverse());
same(longRun.apply(packet(reversed)).kind, "duplicate");
const beforeInvalid = copy(longRun.state);
rejects(() => longRun.apply(packet(state(301, 300, 301))));
same(longRun.state, beforeInvalid);
rejects(() => longRun.apply(packet(state(301, 299, 300))));
same(longRun.state, beforeInvalid);
const zero = new CueBridge({...P, hapticGain: 0}, C);
zero.bind(S0);
same(zero.apply(confirmedPacket).plan.haptic, null);
const selfRead = longRun.readCurrent();
same(longRun.state, beforeInvalid);
check(longRun.isCurrent(selfRead.token));
const english = new CueBridge({...P, locale: "en"}, C);
english.bind(S0);
check(english.apply(confirmedPacket).plan.visual.notice.includes("1 point"));
console.log(JSON.stringify({
  checks,
  confirmedText: confirmed.plan.visual.notice,
  firstNotice: confirmed.plan.narration.identity,
  duplicate: immutableBridge.apply(packet(S0)).kind,
  currentRead: longRun.readCurrent().text,
  retainedStateFields: Object.keys(longRun.state).length,
  evidence: "plan-and-state-tests-only"
}, null, 2));

```

Kết quả của bản chương trình trên:

```json
{
  "checks": 3014,
  "confirmedText": "Đã ghi 1 điểm — hạt giống đã được kiểm tra",
  "firstNotice": "garden-1:1",
  "duplicate": "duplicate",
  "currentRead": "Sẵn sàng kiểm tra hạt giống. Điểm đã xác nhận: 300.",
  "retainedStateFields": 6,
  "evidence": "plan-and-state-tests-only"
}
```

### Cách đọc các kết quả

- `checks` đếm lời khẳng định đã chạy, không phải số người tham gia thử.
- Chuỗi tiếng Việt kiểm tra dữ liệu đầu ra; chưa kiểm tra phông chữ hoặc phát âm.
- `firstNotice` là danh tính phần mềm của xác nhận đầu tiên, không phải tên truy cập.
- `duplicate` cho thấy cùng một snapshot có thể được nhận lại mà không phát ra gói phản hồi mới.
- Vòng 300 lần xác nhận chỉ giữ snapshot hiện tại gồm sáu field. Không có tập ID tăng mãi trong bridge.
- Các tổ hợp tùy chọn và khả năng kiểm tra logic bật/tắt. Một capability bằng `true` do adapter khai báo không chứng minh thiết bị đã phát thành công.

Hai cờ trong `coverage` mô tả điều kiện của **cùng một nhiệm vụ**: `nonvisual=true` đòi hỏi không dựa vào hình ảnh, `silent=true` đòi hỏi không dựa vào âm thanh. Khi cả hai bằng `true`, mô hình trả issue `combined-nonvisual-silent-route-not-modeled` và `canStart=false`, kể cả khi visual lẫn narration đều sẵn sàng. Hai đường thay thế dùng được riêng rẽ không chứng minh có đường dùng được khi đồng thời không nhìn và không nghe; mẫu rung của bài không mang đủ trạng thái. Cần thiết kế một phương án khác, không âm thầm bật lại đầu ra đã tắt.

Cờ `canStart` trong hàm `coverage` là kết quả **đối chiếu đường thông tin trong mô hình**. Không đưa nó lên cửa hàng như chứng nhận trò chơi tiếp cận được. Nó không đánh giá input, định hướng, nhận thức, tốc độ đọc hay chất lượng thực của một modality.

## 9. Giải thích chương trình và biên tích hợp

### 9.1. Xác nhận dữ liệu trước khi thay trạng thái

`apply` gọi `validatePacket` trước khi ghi vào `this.state`. Điều đó ngăn gói “thành công” có điểm nhảy từ 1 lên 20 hoặc một reason không khớp trạng thái làm thay đổi mô hình nửa chừng.

Chương trình nhận số nguyên an toàn, không nhận `NaN`, vô cực, điểm âm hoặc số nguyên vượt miền an toàn. Đối với game có điểm thập phân, phải chọn đơn vị nguyên nhỏ nhất hoặc một hợp đồng số khác rồi đổi kiểm thử; không chỉ bỏ validation.

Kiểm tra cùng revision so sánh theo các field có nghĩa, không phụ thuộc thứ tự key. Mục đích là phát hiện hai sự thật khác nhau mang cùng phiên bản, không từ chối một object có thứ tự serialize khác.

Việc ném lỗi không tự tạo một giao diện báo lỗi tốt. Lớp engine cần bắt lỗi, giữ bản trạng thái cuối hợp lệ, ghi chẩn đoán phù hợp và chọn cách lấy lại baseline. Không tự chuyển lỗi parse thành “bình nước trống”.

### 9.2. Ngữ nghĩa của duplicate, stale và needs-baseline

`duplicate` nghĩa snapshot hiện tại không mới hơn, đã có cùng nội dung. Nó không tạo kế hoạch notice mới.

`stale` nghĩa revision cũ hơn. Bỏ nó để điểm và trạng thái không đi ngược vì kết quả đến muộn.

`needs-baseline` nghĩa bridge không đủ dữ kiện để duy trì hợp đồng notice liên tục. Nguồn gọi cần lấy snapshot đáng tin cậy và `bind` lại. Không gửi haptic bù cho những sự kiện không biết rõ.

`foreign` nghĩa epoch không khớp. Chỉ một hành động đổi ngữ cảnh được chủ sở hữu gameplay cho phép mới gọi `bind` sang phiên khác; bridge không tự chọn phiên mới chỉ vì một gói lạ đến.

Đây là luồng nội bộ minh họa. Nếu dùng qua mạng hoặc qua tiến trình, còn cần thiết kế xác thực nguồn, chụp snapshot nhất quán, thứ tự, kết nối lại và giới hạn bộ đếm. Không coi một chuỗi `epoch` là bằng chứng quyền gửi dữ liệu.

### 9.3. Tại sao token chứa revision?

Một kế hoạch được tạo lúc trạm sẵn sàng có thể chưa được adapter gửi trước khi trạm bị đóng. Nếu thông tin mới làm thông điệp cũ sai, callback cũ phải bị chặn.

Trong ví dụ, mọi revision mới đều vô hiệu hóa token cũ. Đây là chính sách **chỉ phát kế hoạch còn khớp snapshot hiện tại**, đơn giản và bảo thủ. Nó không bảo đảm phát đủ mọi thông báo. Nếu game cập nhật revision liên tục cho thay đổi không liên quan, thông báo trì hoãn có thể bị bỏ nhiều lần.

Trong hệ thống lớn, có thể tách version của các miền ý nghĩa: trạng thái trạm, điểm, focus, chính sách đầu ra. Khi đó cần chứng minh mỗi kênh kiểm tra đúng version của thông tin nó phát, thay vì bỏ luôn kiểm tra revision để “đỡ mất tiếng”. Chính sách nào cũng cần giới hạn trễ và đường đọc lại.

`dispatchIfCurrent` chỉ bao một lần gọi đồng bộ. Nếu `send` tự mở thao tác bất đồng bộ, kiểm tra trước đó không giữ hiệu lực qua `await`. Adapter phải kiểm tra token lần nữa sau công việc chờ và có API hủy đầu ra đang chạy khi cần.

### 9.4. Tắt một kênh là thay đổi chính sách, không là sự kiện gameplay

`setPolicy` tăng `policy`, nhận cả khả năng thực của thiết bị và lựa chọn. Nó không cộng điểm, không phát notice cũ. Token cũ bị vô hiệu hóa ngay cả khi revision gameplay chưa đổi.

Ví dụ người chơi đang ở điểm 1 và tắt rung:

- Snapshot vẫn có điểm 1.
- Nhãn vẫn dùng cùng ý nghĩa.
- Lần vẽ lại không có rung.
- Callback đang chờ với policy trước bị chặn.
- Nếu mô-tơ đã chạy, adapter phải gửi lệnh dừng phù hợp; mô hình lập kế hoạch chưa làm được điều đó.

Capability và preference khác nhau. Người chơi có thể bật rung trong cài đặt nhưng tay cầm hiện tại không hỗ trợ; khi đó không lập kế hoạch rung. Không xóa lựa chọn đã lưu chỉ vì thiết bị tạm ngắt. Khi cắm lại, cập nhật khả năng và áp dụng lựa chọn theo chính sách được mô tả rõ.

### 9.5. Bounded deduplication không phải exactly-once

Mô hình chỉ giữ mốc sequence cùng snapshot và yêu cầu baseline khi mất đoạn. Nó không có cơ chế xác nhận backend đã đọc, không có lưu bền và không đảm bảo người chơi nghe đúng một lần.

Nếu tiến trình sập sau khi âm đã phát nhưng trước khi ghi nhận mốc, một hệ thống có thể phát lại khi khôi phục. Nếu ghi mốc trước khi phát rồi sập, có thể mất hiệu ứng. Bài chọn không tái diễn lịch sử khi `bind`, và dựa vào trạng thái/đọc lại để khôi phục ý nghĩa hiện tại.

Vì vậy, “không tạo kế hoạch cho gói duplicate ở bridge” là phát biểu chính xác hơn “trò chơi bảo đảm mọi người nhận đúng một lần”. Trong triển khai, tách yêu cầu, chấp nhận bởi backend, bắt đầu phát, kết thúc phát và bằng chứng sử dụng. Chúng là những mức quan sát khác nhau.

## 10. Kết nối với giao diện và engine thực

### 10.1. Adapter nhìn thấy và cây truy cập

Một adapter trực quan nhận `plan.visual` và:

1. Cập nhật nhãn và bộ đếm từ dữ liệu hiện tại.
2. Chọn tài nguyên hình và họa tiết.
3. Áp palette phù hợp mà không bỏ các dấu hiệu khác.
4. Bảo đảm nội dung không bị cắt ở mức phóng to đã hỗ trợ.
5. Cập nhật tên, vai trò, trạng thái và mô tả truy cập theo API của nền tảng.
6. Giữ focus ở đúng chỗ; không cướp focus chỉ để thông báo ghi một điểm.

Trong Web, `role="status"` là một cơ chế ngữ nghĩa cho trạng thái không khẩn. Đặc tả WAI-ARIA mô tả role này; ứng dụng vẫn cần kiểm tra cách trình duyệt và công nghệ hỗ trợ thể hiện nó. [W3C: WAI-ARIA 1.2, status](https://www.w3.org/TR/wai-aria-1.2/#status)

Ví dụ cấu trúc tối thiểu:

```html
<section aria-labelledby="seed-station-title">
  <h2 id="seed-station-title">Trạm kiểm tra hạt</h2>
  <p id="station-state">Sẵn sàng kiểm tra hạt giống</p>
  <p id="score-value">Điểm đã xác nhận: 0</p>
  <button id="inspect-state" type="button">Đọc lại trạng thái trạm</button>
  <p id="station-notice" role="status" aria-atomic="true"></p>
</section>
```

Đoạn HTML này không phải game hoàn chỉnh và không có hàm đọc. Nó chỉ cho thấy tên vùng, nút có nhãn và vùng thông báo tách khỏi bộ đếm. Khi cập nhật văn bản từ dữ liệu, dùng đường text an toàn như `textContent`, không đưa chuỗi bản địa hóa hay tên người chơi vào HTML chưa xử lý.

Đừng gắn toàn bộ HUD vào một live region rồi thay mọi giá trị mỗi frame. Một bộ đếm thường xuyên cập nhật có thể làm lời đọc quá tải. Vùng thông báo nên nhận một câu có nghĩa khi sự kiện phù hợp xảy ra; trạng thái đầy đủ có đường truy cập riêng. Với Web, phần giải thích SC 4.1.3 tập trung vào việc giúp công nghệ hỗ trợ nhận thông báo trạng thái mà không cần chuyển focus. [W3C: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)

Nút “Đọc lại” không được vừa làm trình đọc màn hình tự đọc nhãn dài vừa kích hoạt giọng game đọc trùng. Chọn đường tích hợp thích hợp và thử thật. Khi không có adapter narration, đừng hiển thị nút như thể chức năng đã hoạt động.

### 10.2. Sprite, material và post-processing

Với hình trạm trong thế giới 2D/3D:

- Hình dạng phải còn đọc được ở khoảng cách chơi thực tế.
- Họa tiết không nên dựa vào chi tiết mỏng biến mất sau giảm độ phân giải.
- Ánh sáng, bloom, fog và tông màu có thể làm viền ít rõ hơn.
- Trạng thái focus, được chọn và chưa thể dùng phải có quy tắc riêng, không chỉ đổi tint chồng lên nhau.
- Nhãn thay thế nên có nơi hiển thị ổn định khi một nhãn trên thế giới bị che.

Không có một đường viền đáp ứng mọi bối cảnh. Thử trên nền sáng/tối, ở cỡ nhỏ, khi di chuyển camera và khi nhiều đối tượng cùng xuất hiện. Bộ lọc mô phỏng khác biệt màu có thể giúp tìm lỗi nhưng không thay thế phản hồi của người chơi hoặc chứng minh không có vấn đề khác.

### 10.3. Narration, âm báo và haptic adapter

Một giao diện lệnh tích hợp nên biểu đạt ít nhất:

- Nội dung hoặc ID tài nguyên.
- Ngữ cảnh sở hữu.
- Token/phiên bản để hủy.
- Độ ưu tiên và chính sách ngắt.
- Đầu vào locale và các tham số đã kiểm tra.
- Kết quả chấp nhận/từ chối từ backend nếu có.

Không ánh xạ `gain=0.25` trong code thành một mức âm vật lý được chứng nhận. Đây chỉ là giá trị điều khiển mẫu. Tương tự `hapticGain=0.4` không bảo đảm hai thiết bị tạo cảm giác bằng nhau.

Khi narration không sẵn sàng lúc mới mở màn hình, cần một luồng khởi động có thể tiếp cận: khả năng nền tảng, cài đặt hệ thống hoặc giải pháp đã thiết kế. Chờ một nút chỉ có hình để bật narration là vòng phụ thuộc không giải quyết được bằng cú pháp của bridge.

### 10.4. Không che dấu lỗi cấu hình bằng fan-out

Giả sử adapter âm thanh lỗi nhưng nhãn vẫn hiện đúng. Điều đó có thể cho phép một số người tiếp tục; không có nghĩa cấu hình phi thị giác vẫn đầy đủ. Phải cập nhật capability và đánh giá lại đường thông tin theo nhu cầu được người chơi chọn.

Ngược lại, khi người chơi tắt một kênh tùy chọn, đó không nhất thiết là lỗi. Phần mềm không nên spam cảnh báo “rung đã tắt” mỗi lần ghi điểm. Chỉ đưa hướng dẫn khi lựa chọn hiện tại làm thiếu thông tin cần cho chế độ sử dụng đã chọn và cho phép xử lý ở nơi phù hợp.

## 11. Thử nghiệm từ logic đến trải nghiệm

### 11.1. Ba tầng bằng chứng

**Tầng 1: kiểm thử dữ liệu và quyết định.** Chạy chương trình, kiểm tra snapshot, event, mapping, tùy chọn, token, giới hạn bộ nhớ và các phép tính. Đây là tầng bài đã thực hiện.

**Tầng 2: kiểm tra bản dựng đích.** Xem chữ Việt và biểu tượng có thật sự hiển thị, thử lệnh narration, haptic, thiết bị thay thế, focus, cài đặt, tốc độ và đường lỗi. Chụp kết quả ở các kích thước hỗ trợ; đọc thông báo bằng công cụ thật. Bài chưa thực hiện tầng này.

**Tầng 3: thử nhiệm vụ với người chơi.** Có sự đồng ý tham gia, mô tả mục tiêu rõ, cho phép nghỉ/dừng và không gây áp lực phải hoàn thành. Hỏi người chơi hiểu điều gì, quan sát cách họ quyết định, không chỉ hỏi “có thấy âm không”. Không suy tình trạng sức khỏe từ kết quả.

Một người không phân biệt được ý nghĩa sau khi nghe có thể gặp vấn đề nội dung, tốc độ, sự kiện chồng hoặc bối cảnh. Cần điều tra, không quy tất cả cho lỗi người dùng.

### 11.2. Ma trận ca thử tối thiểu cho nhà kính

| Điều kiện | Nhiệm vụ | Điều cần quan sát | Không được kết luận quá mức |
|---|---|---|---|
| Ảnh xám, vẫn có màn hình | Phân biệt ready/checking/unavailable | Nhãn, hình và họa tiết còn đủ rõ | Không chứng minh tiếp cận phi thị giác |
| Âm hiệu ứng tắt | Biết một lần ghi điểm đã hoàn tất | Bộ đếm và thông báo thị giác đúng | Không chứng minh mọi nội dung âm đã có caption |
| Không dùng hình ảnh, narration bật | Đọc lý do chưa dùng trạm và số điểm | Có thể tìm và đọc lại thông tin | Không chứng minh định hướng toàn bản đồ |
| Không có mô-tơ rung | Thực hiện cùng nhiệm vụ | Không mất thông tin chính | Không chứng minh chơi được với mọi thiết bị nhập |
| Chữ Việt phóng to, khung hẹp | Đọc câu xác nhận và chọn thao tác tiếp | Dấu không bị cắt, xuống dòng đúng, focus còn thấy | Không chỉ dựa vào số ký tự |
| Đổi locale khi request đang chờ | Xem lại trạng thái hiện tại | Không trộn ngôn ngữ hoặc phát callback cũ | Không chứng minh mọi catalog đã dịch đủ |
| Đóng/mở HUD sau một xác nhận | Kiểm tra điểm | Đúng số, không lặp hiệu ứng cũ | Không chứng minh lưu qua crash |
| Cắm/rút tay cầm và tắt rung | Tiếp tục nhận biết kết quả | Tùy chọn được tôn trọng, đầu ra cũ dừng | Không chứng minh cảm giác cường độ tương đương |
| Nhiều trạm cùng báo | Xác định trạm nào cần thao tác | Nhận dạng nguồn, ưu tiên và đọc lại rõ | Một chuỗi âm đơn không tự giải quyết phân biệt nguồn |
| Backend narration từ chối | Tìm đường tiếp tục phù hợp | Capability cập nhật và giới hạn được báo tiếp cận | Không che lỗi bằng việc vẫn có chữ |

Ảnh xám và tắt tiếng là kiểm tra loại bỏ một phần đường truyền, không là mô phỏng đầy đủ cuộc sống hoặc khả năng của người khuyết tật.

### 11.3. Ghi nhận kết quả có thể sửa được

Thay vì ghi “accessibility fail”, ghi:

> Trong bản dựng thử X, cửa sổ 640 × 360 logical units, cỡ chữ 150%, thông báo tiếng Việt đã xác nhận bị cắt sau chữ “hạt”. Người thử không tìm được nút đọc lại bằng tay cầm sau khi đóng hộp thoại. Snapshot đúng điểm 1; lỗi quan sát nằm ở reflow và phục hồi focus.

Các số trên là mẫu cách ghi báo cáo, không phải kết quả đã đo trong bài. Báo cáo tốt tách dữ kiện môi trường, bước tái hiện, kết quả thực, mong đợi và giới hạn quan sát.

Không ghi dữ liệu chẩn đoán sức khỏe không cần thiết. Nếu cần nghiên cứu trải nghiệm đa dạng, dùng quy trình đồng ý, bảo vệ dữ liệu và phạm vi thu thập phù hợp với dự án.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra và sửa |
|---|---|---|
| Không phân biệt được hai trạng thái khi bỏ màu | Màu đang giữ toàn bộ nghĩa | Thêm nhãn có nội dung, hình/họa tiết rõ; thử ở cỡ thực |
| Hình và nhãn đều có nhưng không dùng được khi không nhìn | Chỉ thêm hai dấu hiệu thị giác | Xác định thông tin cần thiết và triển khai đường phi thị giác tương ứng |
| Âm thành công phát trước khi điểm được xác nhận | UI tự suy từ input hoặc animation | Chỉ phát notice từ giao dịch đã xác nhận; trạng thái chờ có tên riêng |
| Điểm tăng lại khi mở HUD | Dùng sự kiện để tăng cả HUD lẫn gameplay | Chiếu bộ đếm từ snapshot, hydrate không replay |
| Cùng một kết quả đọc hai lần | Hai hệ narration hoặc hai subscriber cùng sở hữu | Chọn chủ sở hữu thông báo, quản lý bind/unbind và thử với công cụ thật |
| Tắt rung nhưng callback cũ vẫn chạy | Chỉ kiểm tra setting lúc lập lệnh | Token policy trước dispatch, hủy lệnh đang chạy ở adapter |
| Trạm đã đổi trạng thái nhưng lời đọc còn mô tả bản cũ | Không gắn lời đọc với version/ngữ cảnh | Kiểm tra token sau công việc chờ; cho đọc lại trạng thái mới |
| Nhãn “khóa” không cho biết bước tiếp theo | Biểu tượng thay cho lý do | Giữ reason có ngữ nghĩa và bước khắc phục cụ thể |
| Bản dịch bị trộn giữa hai ngôn ngữ | Các backend tự tạo chuỗi ở thời điểm khác nhau | Mô hình locale rõ, snapshot chính sách đồng bộ, hủy request locale cũ |
| Thông báo đúng nhưng bị che hoặc cắt | Chưa thử reflow, safe area, lớp modal | Kiểm tra bản dựng với chữ Việt lớn và khung hẹp |
| Hàng đợi đọc kéo dài đến màn hình sau | Không giới hạn hoặc không hủy theo ngữ cảnh | Quy định giới hạn, nhóm/chọn ưu tiên và hủy khi đổi scene |
| Ghi “đã nghe” chỉ vì API trả success | Nhầm chấp nhận lệnh với cảm nhận | Ghi đúng mức bằng chứng, thử đầu ra thực và nhiệm vụ |
| Không rung làm mất toàn bộ xác nhận | Dùng haptic là kênh duy nhất | Thêm thông tin tương đương ở đường khác; không ép bật lại |
| Gói mất đoạn khiến phát phản hồi sai | Đoán notice từ điểm tăng hoặc bỏ qua sequence | Yêu cầu baseline, không tạo lịch sử giả |
| Câu hướng dẫn “chọn ô xanh” vẫn không hiểu | Chỉ dẫn dựa trên đặc tính cảm giác | Gọi tên/ý nghĩa điều khiển và thao tác; vị trí chỉ bổ sung |
| Báo đạt vì có nhiều icon | Đếm tài nguyên thay vì kiểm tra thông tin | Thử từng nhiệm vụ, bỏ từng đường và ghi thông tin còn thiếu |

Trong từng ca, trước hết xác định lỗi thuộc **sự thật gameplay**, **chuyển sang ngữ nghĩa**, **chính sách đầu ra**, **adapter**, hay **khả năng sử dụng trong bối cảnh**. Thay một màu không sửa được sự kiện phát trước commit; thêm token không sửa được câu tiếng Việt bị cắt.

## 13. Bài thực hành

Các bài độc lập. Trừ khi đề nói khác, dùng dữ kiện và class của phần 8, bắt đầu với một `CueBridge(P, C)` mới và `bind(S0)`. Không cần âm thanh thật để làm phần logic; mọi khẳng định về cảm nhận phải chờ thử nghiệm riêng.

### Bài 1: kiểm toán một nhãn chỉ có màu

Một game có hai nút cùng hình vuông và cùng kích thước. Nút được chọn chỉ đổi từ xám sang xanh; nút chưa thể dùng chỉ đổi từ xám sang đỏ. Không có văn bản trạng thái. Hướng dẫn viết “chọn nút xanh”.

Yêu cầu:

1. Viết lại dấu hiệu cho focus và unavailable, giữ hai khái niệm này khác nhau.
2. Viết lại hướng dẫn không dựa riêng vào màu hay vị trí.
3. Nêu một phương án ngoài thị giác cho tên, vai trò và lý do không khả dụng.
4. Nêu hai kiểm tra bản dựng và một điều không thể kết luận từ ảnh xám.

### Bài 2: xác nhận một lần và đọc lại

Với bridge mới, lần lượt:

- Áp `packet(state(1, 0, 0, "checking"))`.
- Áp `packet(state(2, 1, 1), "scored")`.
- Áp lại đúng gói `scored` vừa rồi.
- Gọi `readCurrent()`.
- Gọi `bind(state(2, 1, 1))`.

Cho biết điểm sau từng bước, số **kế hoạch notice mới** được tạo, và vì sao đọc lại không nên phát âm xác nhận cũ. Phân biệt số kế hoạch với số lần người chơi thực sự nghe.

### Bài 3: đối chiếu đường thông tin

Tạo ba cấu hình riêng, mỗi cấu hình bind baseline ban đầu:

- A: `P` nhưng `narration=false`, capability `C`.
- B: `P`, capability `C` nhưng `visual=false`.
- C: `P` nhưng `narration=false`, capability `C` nhưng `visual=false`.

Với mỗi cấu hình, tính kết quả `coverage` cho `{nonvisual:true, silent:false}` và `{nonvisual:false, silent:true}`. Sau đó dùng bridge mới với nguyên `P, C` và xét `{nonvisual:true, silent:true}`. Giải thích vì sao có cả visual, narration, sound và haptics vẫn chưa bảo đảm một đường dùng được trong điều kiện kết hợp đó.

### Bài 4: chính sách thay đổi khi callback đang chờ

Bridge mới áp một gói `scored` có state `(revision=1, noticeSeq=1, score=1)`. Lưu token trả về. Sau đó gọi `setPolicy({...P, haptics:false, sound:false})`.

Yêu cầu:

1. Token cũ có còn hợp lệ không?
2. Gọi `dispatchIfCurrent` với token cũ có chạy callback không?
3. Bộ đếm điểm có đổi không?
4. Nếu mô-tơ đã chạy trước khi tắt, phần nào phải dừng nó?
5. Đổi locale sau đó sang `en` có tự replay notice không?

### Bài 5: gói mất đoạn và lỗi nguyên tử

Bridge mới bind `state(2, 1, 1)`.

- Gói A: `packet(state(5, 4, 4), "scored")`.
- Gói B: `packet(state(3, 2, 9), "scored")`.
- Gói C: `packet(state(3, 2, 1, "unavailable", "no-water"), "blocked")`.

Áp A rồi B rồi C, không bind lại ở giữa. Với từng gói, ghi loại kết quả hoặc lỗi, snapshot có thay đổi không, và thông tin người chơi cần sau C. Không suy ra rằng A đã thực hiện ba lần ghi điểm trong bridge.

### Bài 6: kế hoạch kiểm tra tính tương đương

Bạn có một prototype chỉ phát kế hoạch phần mềm như bài, chưa có renderer, audio, narration hay haptic adapter. Một người đề xuất ghi “đã hỗ trợ đầy đủ vì 3.014 check đều qua”.

Hãy viết:

- Một mô tả kết quả đúng mức bằng chứng.
- Ba nhiệm vụ kiểm tra trong bản dựng, có một nhiệm vụ dùng câu tiếng Việt dài ở khung hẹp.
- Một nhiệm vụ phi thị giác với cách đọc lại và một trường hợp backend không sẵn sàng.
- Cách xin phép, cho dừng và ghi nhận kết quả khi thử với người chơi.
- Các lý do chưa thể dùng kết quả hiện tại để tuyên bố tuân thủ toàn bộ WCAG hoặc XAG.

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1.** Có thể dùng viền focus dày có độ tách nền đủ rõ kèm chỉ dấu “Đang chọn”; unavailable có hình khóa, nhãn “Chưa thể kiểm tra: bình nước trống” và bước “Nạp nước”. Không cho focus và unavailable dùng cùng một tín hiệu không giải thích. Hướng dẫn: “Chọn Trạm kiểm tra hạt, dùng thao tác Tương tác. Nếu bình nước trống, chọn Nạp nước”. Đường narration phải nêu tên/chức năng/trạng thái và có cách truy cập bằng input phù hợp. Thử focus ở nhiều nền và nhãn ở cỡ chữ lớn; ảnh xám không chứng minh dùng được không nhìn hay không nghe.

**Bài 2.** Điểm lần lượt là 0, 1, 1, 1, 1. Chỉ bước áp thành công lần đầu tạo kế hoạch notice mới; gói trùng trả `duplicate`, `readCurrent` tạo yêu cầu đọc trạng thái hiện tại, `bind` tạo baseline không replay. Thao tác đọc lại không đại diện một commit mới, nên không có lý do rung/âm xác nhận cũ. Số lần thực sự nghe không có trong phép thử logic; backend và người chơi có thể trì hoãn, từ chối hoặc không dùng đầu ra.

**Bài 3.** A không đạt yêu cầu nonvisual nhưng đạt silent nhờ đường visual; B đạt nonvisual nhờ narration nhưng không đạt silent vì không có visual; C không đạt cả hai. C có thêm issue `no-complete-current-state-route`; với từng yêu cầu sẽ có thêm issue chuyên biệt. Âm hai loại và mẫu rung chỉ truyền loại sự kiện, không mang đầy đủ reason và số điểm. Không được xem hai phương tiện chưa đủ ngữ nghĩa là một phương án đầy đủ bằng cách cộng chúng lại. Với nguyên `P, C` nhưng đồng thời `nonvisual=true, silent=true`, kết quả vẫn là `canStart=false`, có issue `combined-nonvisual-silent-route-not-modeled`: visual không dùng được trong điều kiện thứ nhất, narration không dùng được trong điều kiện thứ hai, còn âm ngắn và rung chưa mang đủ trạng thái.

**Bài 4.** Token cũ sai vì `policy` đã tăng; callback không chạy; điểm vẫn bằng 1. Kế hoạch không có sound/haptic sau thay đổi. Nếu đầu ra vật lý đã bắt đầu, adapter chịu trách nhiệm hủy/dừng với API phù hợp; việc không tạo kế hoạch tiếp theo không tự dừng mô-tơ. Đổi locale chỉ chiếu lại trạng thái và vô hiệu token policy cũ; không replay notice.

**Bài 5.** A trả `needs-baseline` vì sequence tăng từ 1 lên 4; snapshot vẫn ở revision 2, điểm 1. B ném lỗi do `expectedScore=1+1=2` khác điểm 9; snapshot vẫn giữ nguyên. C hợp lệ: revision 3, sequence 2, điểm vẫn 1, phase unavailable với reason no-water. Nhãn phải nói bình nước trống và bước nạp nước; lời đọc nếu bật/hỗ trợ mang cùng ý nghĩa. Snapshot hiện tại và đọc lại vẫn truy cập được sau thông báo ngắn.

**Bài 6.** Có thể báo “Mô hình dữ liệu, kế hoạch kênh, chống duplicate và token đã qua 3.014 phép khẳng định; chưa kiểm tra đầu ra hay khả năng sử dụng”. Bản dựng cần kiểm tra ready/checking/unavailable trong ảnh xám, ghi điểm khi âm tắt, và câu “Đã ghi 1 điểm — hạt giống đã được kiểm tra” với phông mục tiêu, chữ lớn, khung hẹp. Nhiệm vụ phi thị giác là tìm trạng thái trạm, đọc lý do thiếu nước và đọc lại điểm; narration không sẵn sàng phải có quy trình cấu hình/giới hạn tiếp cận được. Khi thử với người chơi, giải thích mục tiêu, xin đồng ý, cho nghỉ/dừng và không suy chẩn đoán từ kết quả. Logic không kiểm tra input, font, focus, narration thực, thiết bị, thời gian, toàn bộ nội dung và phạm vi tiêu chuẩn; không đủ để tuyên bố tuân thủ.

</details>

## 14. Câu hỏi tự kiểm tra

Tự trả lời trước khi nhìn lại phần giải thích của bài:

1. Hai icon khác hình nhưng chỉ có trên màn hình có tự tạo đường phi thị giác không?
2. Vì sao một accessible name không nhìn thấy chưa thay thế được dấu hiệu trực quan ngoài màu cho người vẫn dùng mắt?
3. Khi nào dùng snapshot, khi nào dùng notice, và thao tác đọc lại đọc cái gì?
4. Vì sao `haptics=true` trong preference khác `haptics=true` trong capability?
5. Token cũ sau đổi policy có thể bị từ chối dù điểm và revision gameplay không đổi không?
6. `needs-baseline` có nghĩa đã biết mọi sự kiện bị thiếu không?
7. Vì sao không cho rằng API chấp nhận narration nghĩa người chơi đã hiểu?
8. Phải bổ sung bằng chứng nào trước khi nói một nhiệm vụ có phương án không nhìn phù hợp?

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. **Không.** Hai icon khác hình vẫn cần được nhìn thấy. Chúng có thể giúp không phụ thuộc màu, nhưng thông tin thiết yếu cần đường phi thị giác tương ứng nếu nhiệm vụ phải thực hiện không nhìn.
2. **Vì hai cách biểu đạt phục vụ hai đường truy cập khác nhau.** Accessible name có thể được công nghệ hỗ trợ sử dụng nhưng không nhất thiết hiện trên màn hình; người nhìn được nhưng khó phân biệt màu vẫn cần nhãn nhìn thấy, hình hoặc họa tiết rõ nghĩa.
3. **Snapshot cho sự thật hiện tại, notice cho chuyển tiếp mới đã xác nhận.** Đọc lại lấy mô tả snapshot hiện tại. Nếu dùng đọc lại để chạy lại notice, mở HUD hoặc hỏi lại điểm có thể phát hiệu ứng cũ dù không có commit mới.
4. **Preference là lựa chọn, capability là khả năng đang được adapter báo.** Chỉ khi cả hai cho phép và gain lớn hơn 0 mới lập kế hoạch rung. Thiết bị tạm ngắt không phải lý do xóa lựa chọn đã lưu; khai báo capability cũng chưa chứng minh đầu ra vật lý đã thành công.
5. **Có.** Token chứa policy ngoài revision gameplay. Đổi tùy chọn, locale hoặc khả năng thiết bị tăng policy, nên callback cũ bị từ chối dù điểm không đổi; đầu ra đã chạy cần adapter hủy riêng.
6. **Không.** needs-baseline nói bridge thiếu căn cứ để duy trì luồng liên tục, không mô tả nội dung các notice bị mất. Lấy snapshot tin cậy để khôi phục trạng thái, không tự bịa hiệu ứng bù từ chênh lệch điểm.
7. **Vì chấp nhận lệnh chỉ là một mức bằng chứng phần mềm.** Backend còn có thể hoãn hoặc thất bại, đầu ra có thể không được người chơi dùng hay hiểu. Phải phân biệt yêu cầu, chấp nhận, phát thực tế và kết quả nhiệm vụ.
8. **Cần kiểm tra bản dựng và nhiệm vụ với phương tiện thực tế.** Xác minh đường nhập/focus/đọc lại, nội dung narration, capability lỗi, thời gian và khả năng hiểu với người chơi đồng ý tham gia, có quyền dừng. Ảnh xám, nhiều icon hoặc check logic không đủ; nếu đồng thời không nhìn và không nghe, mô hình hiện tại còn thiếu đường đầy đủ.

</details>

## 15. Checklist nghiệm thu

Khi đưa thiết kế vào dự án, đối chiếu các điểm sau:

- [ ] Mỗi sự thật quan trọng có tên và hệ quả rõ, không chỉ tên màu.
- [ ] Có dấu hiệu trực quan không phụ thuộc màu cho trạng thái mang nghĩa.
- [ ] Nhãn, hình, âm và lời đọc không mâu thuẫn về commit.
- [ ] Nhu cầu phi thị giác được phân tích theo đủ thông tin của nhiệm vụ.
- [ ] Rung và âm bổ sung có thể tắt mà không tự bật lại.
- [ ] Có đường đọc/xem lại trạng thái hiện tại sau khi hiệu ứng ngắn kết thúc.
- [ ] Thông báo không cướp focus ngoài ý định.
- [ ] Gắn lại giao diện không cộng điểm hoặc phát lại lịch sử giả.
- [ ] Callback kiểm tra ngữ cảnh và chính sách sau công việc chờ.
- [ ] Mất khả năng thiết bị làm cập nhật coverage, không che lỗi.
- [ ] Chữ Việt, cỡ chữ lớn, focus và đầu ra thật được thử trên bản dựng đích.
- [ ] Báo cáo kết quả tách kiểm tra mô hình, bản dựng và thử nhiệm vụ với người chơi.

Không phải mọi ô đều được chương trình ở bài kiểm tra. Một checklist là lời nhắc về công việc cần xác minh, không phải cách thay thế bằng chứng.

## 16. Tài liệu tham khảo

Các liên kết được mở để kiểm tra khi soạn bài. Quy trình nhà kính, giao thức sequence, thông số rung và toàn bộ chương trình/bài tập là ví dụ học tập tự xây dựng, không phải mã mẫu được các nguồn chứng nhận.

1. [Xbox Accessibility Guideline 103: Additional cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues): phân biệt bổ sung tín hiệu ngoài màu và đường cảm nhận khác.
2. [Xbox Accessibility Guideline 106: Screen narration](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-106-screen-narration): đặt câu hỏi về thông tin UI, focus, trạng thái và lượng lời đọc.
3. [Xbox Accessibility Guideline 110: Haptic feedback](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-110-haptic-feedback): quyền tắt/điều chỉnh rung và phương án khác.
4. [W3C: Understanding SC 1.4.1, Use of Color](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html): giải thích phạm vi phương tiện trực quan ngoài màu trong nội dung Web.
5. [W3C: Understanding SC 1.3.3, Sensory Characteristics](https://www.w3.org/WAI/WCAG22/Understanding/sensory-characteristics.html): chỉ dẫn không chỉ dựa vào thuộc tính cảm giác.
6. [W3C: Understanding SC 4.1.3, Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): trạng thái có thể được công nghệ hỗ trợ nhận mà không cần chuyển focus.
7. [W3C: WAI-ARIA 1.2, role status](https://www.w3.org/TR/wai-aria-1.2/#status): ngữ nghĩa Web cho status; không phải API narration chung của mọi engine.

Các tài liệu Understanding của W3C là giải thích hỗ trợ; đánh giá yêu cầu phải tham chiếu tiêu chí và phạm vi áp dụng tương ứng. Một game native không tự trở thành tuân thủ toàn bộ một tiêu chuẩn Web chỉ vì thêm ARIA vào một prototype. Với engine hoặc nền tảng cụ thể, kiểm tra API, phiên bản, bản xuất và công nghệ hỗ trợ thực sự được hỗ trợ.
