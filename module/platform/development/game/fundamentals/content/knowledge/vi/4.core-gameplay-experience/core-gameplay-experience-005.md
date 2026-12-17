# Cân bằng thử thách với năng lực người chơi

> **Trọng tâm bài học:** giữ một thử thách có ý nghĩa đối với mục tiêu trải nghiệm, đồng thời cho người chơi đủ thông tin, cơ hội học và cách điều chỉnh để tham gia vào thử thách ấy. **Nguyên tắc cốt lõi:** phân biệt yêu cầu của luật, rào cản ngoài chủ đích và trải nghiệm được báo cáo trước khi đổi tham số; cân bằng không có nghĩa là buộc mọi người thắng với cùng một tỷ lệ.

## Mục tiêu học tập

- Tách yêu cầu của nhiệm vụ, kết quả thực hiện và trải nghiệm mà người chơi báo cáo.
- Phân tích một cơ chế thành những yêu cầu về thao tác, suy luận, ghi nhớ và quản lý nguồn lực.
- Chọn tham số điều chỉnh phù hợp với loại khó khăn đang quan sát, thay vì chỉ tăng hoặc giảm một nhãn độ khó.
- Thiết kế một phép thử có bản dựng, cấu hình, điều kiện và mẫu số rõ ràng.
- Xây dựng một nguyên mẫu luật có cửa sổ hành động, ghi nguyên nhân thất bại và chỉ đề nghị thay đổi giữa các lượt thử.

## 1. Ba thứ cần tách khi nói một màn chơi “khó”

Giả sử một màn yêu cầu đưa ba kiện hàng qua cầu. Người chơi mới thất bại ở kiện đầu, còn người đã chơi nhiều lần hoàn thành cả ba. Cùng một cấu hình chưa tạo ra cùng một trải nghiệm. Để quyết định nên thay đổi gì, cần tách ba lớp:

| Lớp | Điều cần mô tả | Ví dụ bằng chứng |
| --- | --- | --- |
| Yêu cầu được thiết kế | Hệ thống đòi hỏi hành động, thông tin và giới hạn nào? | Cầu mở trong 1.200 ms; người chơi phải xác nhận sau tín hiệu |
| Kết quả thực hiện | Người chơi đã làm gì trong điều kiện ấy? | 2 lần bấm sớm, 1 lần bấm sau hạn, 2 lần qua được |
| Trải nghiệm được báo cáo | Người chơi diễn giải thử thách ra sao và muốn tiếp tục thế nào? | “Tôi biết phải đợi, nhưng cửa đóng trước khi tôi kịp thao tác” |

Không dùng một lớp để khẳng định chắc chắn lớp khác. Năm lần thắng không chứng minh người chơi thấy hấp dẫn. Năm lần thua không chứng minh họ thiếu kỹ năng: có thể chữ hướng dẫn chưa đọc được, thiết bị mất kết nối hoặc họ đang thử xem luật xử lý bấm sớm ra sao.

Trong bài này, **thử thách** chỉ yêu cầu mà thiết kế đặt ra; **độ khó được cảm nhận** chỉ cách người chơi trải nghiệm yêu cầu đó trong một bối cảnh cụ thể. Đây là cách dùng thuật ngữ để làm việc nhất quán, không phải thang đo tâm lý chuẩn hóa.

**Năng lực** cũng không phải một nhãn cố định gắn vào con người. Một người có thể lập kế hoạch tốt nhưng chưa quen tay cầm; người thành thạo game này có thể chưa biết quy ước của game khác. Buổi thử hôm nay còn chịu tác động của hướng dẫn, sự mệt mỏi, cấu hình hỗ trợ và điều kiện thiết bị. Vì vậy, kết luận phù hợp là “ở bản dựng B, với cửa sổ W và cách điều khiển C, người thử thường bỏ lỡ tín hiệu”, không phải “người này là người chơi kém”.

### Một cách dùng ý tưởng cân bằng mà không biến thành công thức

Có thể dùng câu hỏi “thử thách có đang vượt quá hoặc thấp hơn điều người chơi muốn đối mặt không?” để đặt giả thuyết. Nhưng không có phép tính trong bài này bảo đảm tạo ra trạng thái tập trung, thích thú hay một tỷ lệ thắng tối ưu cho mọi game.

Một game giải đố có thể chủ đích cho phép dừng rất lâu trước một quyết định. Một game luyện tốc độ có thể khuyến khích lặp lại đường chạy đã thuộc. Hai kiểu đó không phải đều cần duy trì cùng một nhịp thất bại. Hãy định nghĩa trải nghiệm mong muốn trước khi chọn chỉ số và ngưỡng.

## 2. Phân rã thử thách trước khi xoay tham số

Một màn có thể đồng thời đòi hỏi quan sát tín hiệu, chọn phương án và thực hiện thao tác. Nếu người chơi không đọc được tín hiệu, kéo dài thời gian chịu đòn có thể làm màn dễ hơn nhưng không sửa được chỗ họ không hiểu.

| Loại yêu cầu | Câu hỏi chẩn đoán | Tham số có thể thử | Cần giữ lại điều gì? |
| --- | --- | --- | --- |
| Nhận biết | Người chơi có thấy và phân biệt được tín hiệu không? | Kích thước, độ tương phản, ký hiệu bổ sung, vị trí thông báo | Thông tin cần thiết trước lựa chọn |
| Thao tác | Họ biết cần làm gì nhưng có thực hiện được không? | Cửa sổ nhận lệnh, số lần nhấn, độ chính xác yêu cầu | Quan hệ giữa ý định và kết quả |
| Suy luận | Họ thiếu luật, thiếu dữ kiện hay chọn sai từ dữ kiện đúng? | Gợi ý theo yêu cầu, số quan hệ cần kết hợp, ví dụ hướng dẫn | Quyết định cốt lõi muốn người chơi tự giải |
| Ghi nhớ | Họ phải giữ bao nhiêu thông tin không còn nhìn thấy? | Nhật ký mục tiêu, dấu mốc, khả năng xem lại thông tin | Phần ghi nhớ thật sự phục vụ thiết kế |
| Quản lý nguồn lực | Có đủ khả năng hồi phục sau một sai sót không? | Nguồn cung, mức tiêu hao, trần, checkpoint | Đánh đổi giữa phương án, không chỉ tổng số lượng |
| Phối hợp | Lỗi do cá nhân, chia vai hay thông tin giữa người chơi? | Khoảng đồng bộ, khả năng gọi tín hiệu, nhiệm vụ từng vai | Sự phụ thuộc có ý nghĩa, không ép cùng loại thao tác |

Bảng là công cụ phân tích do bài học đề xuất. Các hàng không phải nhóm người dùng và không loại trừ nhau. Một thay đổi có thể chạm nhiều hàng; cần ghi nhận điều đó thay vì coi nó là phép thử một biến sạch.

### Thử thách có chủ đích và rào cản ngoài chủ đích

Trong game chạy nhảy, chọn điểm bật có thể là thử thách cốt lõi. Nút quá nhỏ, thông báo chỉ phân biệt bằng màu hoặc không thể đổi phím có thể là rào cản không liên quan tới việc chọn điểm bật. Xóa rào cản ấy không bắt buộc phải xóa quyết định cốt lõi.

XAG 108 khuyến nghị nhiều mức cấu hình cùng khả năng điều chỉnh từng cơ chế, thay vì coi mọi nhu cầu là một núm “dễ/khó”. Người chơi cũng nên có thể đổi độ khó mà không mất tiến độ. Đây là định hướng khả năng tham gia, không phải bằng chứng rằng một preset cụ thể đã phù hợp với trò chơi đang làm. [XAG 108 — Difficulty options](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options).

Với nguyên mẫu trong bài, việc nới cửa sổ nhận lệnh giữ lại hành động đợi tín hiệu rồi xác nhận. Đổi sang tự động qua cổng là một lựa chọn khác: nó bỏ yêu cầu thao tác định thời. Có thể cung cấp cả hai, nhưng phải mô tả đúng điều mỗi lựa chọn thay đổi khi tổ chức thử.

## 3. Cân bằng là một đường học, không chỉ một mức khởi đầu

### Cho người chơi một cách học luật

Một đường học nhỏ có thể gồm:

1. **Nhận biết:** xem một tín hiệu, không bị phạt; hệ thống chỉ ra hành động tương ứng.
2. **Thử riêng:** thực hiện cơ chế đó trong một tình huống ít nhiễu, có cách bắt đầu lại nhanh.
3. **Kết hợp:** giữ cơ chế cũ và thêm một yêu cầu đã giải thích rõ.
4. **Vận dụng:** gặp bố cục mới, vẫn áp dụng được quy tắc nhất quán.
5. **Tự chọn mức thử thách:** người chơi xem mô tả, thử và đổi lựa chọn nếu muốn.

Đây là một mẫu tổ chức, không phải thứ tự bắt buộc của mọi thể loại. Game khám phá có thể để người chơi tự tìm thứ tự. Điều cần bảo vệ là người chơi có khả năng hình thành giả thuyết và nhận phản hồi đủ rõ để sửa giả thuyết ấy.

Tăng số đối tượng, giảm thời gian và giấu thêm thông tin cùng lúc có thể tạo một màn khó hơn, nhưng làm nguyên nhân khó xác định. Trong một vòng thử hẹp, nên giữ ổn định các yếu tố khác và thay tham số đang cần kiểm chứng.

### Tách độ khó của hành động khỏi giá phải trả khi thất bại

Hai màn cùng yêu cầu nhảy qua một khoảng cách có thể khác hẳn nhau nếu:

- Màn A cho thử lại ngay trước chỗ nhảy.
- Màn B buộc đi lại mười phút nội dung đã thuộc.

Điểm nhảy không đổi, nhưng chi phí thử và khả năng thực hành khác nhau. Nếu mục tiêu là học thao tác, giảm đoạn phải lặp lại có thể phù hợp hơn nới khoảng nhảy. Nếu thất bại kéo theo mất tài nguyên, phải ghi cả tài nguyên mất và thời gian để phục hồi; chỉ ghi “số lần chết” sẽ bỏ sót phần chi phí đó.

### Giữ khoảng nghỉ và quyền lựa chọn

Không suy ra rằng người vừa thắng liên tục luôn muốn màn tiếp theo khó hơn. Họ có thể muốn thử một phương án khác, thưởng thức một đoạn đã thành thạo hoặc chỉ thư giãn. Đề nghị thử thách cao hơn là một cách thiết kế; ép tăng ngay sau mọi thành công là một cách khác và cần được kiểm chứng riêng.

Tên preset nên mô tả tác động, chẳng hạn “Cửa sổ rộng” hoặc “Thời gian phản hồi ngắn”, thay vì chế giễu lựa chọn của người chơi. Hướng dẫn Game Accessibility Guidelines cũng nhấn mạnh khoảng lựa chọn rộng và cách đặt tên tôn trọng. [Offer a wide choice of difficulty levels](https://gameaccessibilityguidelines.com/offer-a-wide-choice-of-difficulty-levels/).

## 4. Đọc dữ liệu mà không chẩn đoán quá mức

Một bản ghi tốt cần giúp phân biệt các câu chuyện dẫn tới cùng kết quả “không qua”. Với cơ chế xác nhận theo tín hiệu, tối thiểu cần biết:

| Trường | Dùng để làm gì? | Không được suy ra trực tiếp |
| --- | --- | --- |
| Mã bản dựng và cấu hình | So sánh đúng luật đã chạy | Hai bản có cùng tên mức chắc cùng tham số |
| Mã phiên, số lượt và mã lượt hoạt động | Không gộp hai lần thử hoặc nhận callback cũ | Mỗi dòng nhận được là một thất bại mới |
| Mốc tín hiệu và hạn nhận | Tái hiện điều kiện chấp nhận | Khoảng cách thời gian là phản xạ sinh học của người chơi |
| Kết quả sớm/đúng/muộn/không có lệnh | Chọn câu hỏi điều tra tiếp | Bấm sớm luôn do thiếu kiên nhẫn |
| Lượt bị hủy hoặc gián đoạn | Giữ mẫu số có thể giải thích | Có thể xóa im lặng mọi lượt bất lợi |
| Cách nhập và điều kiện thử | Phân biệt thay đổi thiết bị với thay đổi luật | Tỷ lệ cao hơn luôn do người chơi học tốt hơn |
| Câu trả lời sau thử | Kiểm tra cách hiểu và mức mong muốn | Một câu “ổn” chứng minh mọi thành phần đều ổn |

### Mẫu số và thời điểm quan sát

Với một khối 5 lượt đã hoàn thành, tỷ lệ qua là số lượt qua chia cho 5. Nếu mới thực hiện 2 lượt, ghi `2/2 đã thực hiện, khối chưa hoàn thành`, không trình bày như kết quả đầy đủ của một khối 5 lượt.

Khi hủy một lượt vì mất tiêu điểm hoặc mất thiết bị, lưu lý do và số lần hủy. Có thể tổ chức lại lượt theo quy tắc đã định, nhưng kết quả cần nói rõ có bao nhiêu gián đoạn. Nếu người chơi có thể tự hủy bất kỳ lần khó nào rồi chỉ giữ lần thuận lợi, tỷ lệ cuối không còn trả lời cùng câu hỏi ban đầu.

Trong thử nghiệm nhỏ, xem từng dấu vết trước khi xem trung bình. Một người thường bấm sớm và một người thường bấm muộn có thể cùng đạt `2/5`, nhưng hai vấn đề có thể cần hai thay đổi khác nhau. Cũng không mặc định bấm muộn là vấn đề tốc độ: cần hỏi họ thấy tín hiệu nào, định làm gì và gặp điều gì khi thao tác.

### Một phiếu quan sát ngắn

Trước khối thử, chốt: bản dựng, preset, thiết bị, hướng dẫn được dùng và cách ghi trợ giúp. Sau khối thử, hỏi theo thứ tự:

1. “Bạn đang đợi điều gì trước khi xác nhận?”
2. “Ở lượt không qua vừa rồi, bạn định làm gì?”
3. “Bạn muốn giữ thời gian hiện tại, nới ra hay thử ngắn hơn? Vì sao?”

Không mở bằng “mức này quá khó đúng không?”, vì câu đó đã gợi sẵn cách giải thích. Trong phiên chơi thử thực tế, chỉ thu dữ liệu cần cho câu hỏi thiết kế và cho người thử biết mục đích ghi nhận. Mã mẫu dưới đây không gửi dữ liệu lên mạng và không tạo hồ sơ cá nhân.

## 5. Chọn cách điều chỉnh và chỗ áp dụng

```mermaid
flowchart TD
    A["Chốt trải nghiệm và nhiệm vụ cần thử"] --> B["Kiểm tra người chơi nhận đúng luật và tín hiệu"]
    B --> C{"Có rào cản giao diện hoặc thiết bị?"}
    C -->|"Có"| D["Sửa hoặc cấu hình hỗ trợ rồi thử lại"]
    C -->|"Chưa thấy"| E["Chạy khối thử với cấu hình được giữ cố định"]
    E --> F["Đọc dấu vết và hỏi trải nghiệm mong muốn"]
    F --> G{"Bằng chứng đủ cho thay đổi nhỏ?"}
    G -->|"Chưa"| H["Giữ cấu hình và kiểm tra giả thuyết cụ thể"]
    G -->|"Có"| I["Đề nghị đổi một tham số giữa các khối"]
    I --> J["Người chơi chọn và chạy khối đối chiếu"]
    D --> B
    H --> E
    J --> F
```

### Ba cách thường dùng

| Cách | Quyền điều khiển | Đánh đổi cần quan sát |
| --- | --- | --- |
| Đường tiến triển do tác giả đặt | Nội dung và tham số thay theo màn hoặc mốc đã thiết kế | Người vào sau hoặc học khác nhịp có thể gặp bước tăng quá lớn |
| Người chơi tự chọn | Chọn preset hoặc từng hỗ trợ, có mô tả tác động | Cần cho phép thử và đổi; người mới chưa chắc biết preset nào hợp |
| Hệ thống đề nghị hoặc thích nghi | Dùng dấu vết để đề nghị/đổi theo một chính sách | Phải xác định dữ liệu thiếu, ranh giới đổi, quyền từ chối và tính nhất quán |

Không cần triển khai cả ba trong nguyên mẫu đầu. Một vài preset có mô tả và cách thử lại nhanh thường đủ để kiểm tra giả thuyết về một cơ chế. Việc có thuật toán điều chỉnh không tự làm game cân bằng hơn.

### Hàng rào cho một chính sách thích nghi

Nếu chọn thử điều chỉnh động, cần chốt rõ:

- **Tín hiệu đầu vào:** tỷ lệ qua, kiểu lỗi, thời gian hoàn tất và phản hồi nào được dùng?
- **Điều kiện đủ:** cần bao nhiêu lượt hợp lệ, có đổi thiết bị hoặc trợ giúp giữa chừng không?
- **Ranh giới đổi:** sau một lượt, sau một khối hay tại checkpoint?
- **Biên độ:** chỉ đổi một mức mỗi lần hay cho phép nhảy nhiều mức?
- **Khoảng giữ:** có đủ cơ hội quan sát cấu hình mới trước khi đề nghị đổi tiếp không?
- **Quyền kiểm soát:** người chơi được thấy, chấp nhận, từ chối và khóa cấu hình như thế nào?
- **Dữ liệu bất thường:** mất kết nối, callback trễ hoặc lượt hủy dẫn tới giữ cấu hình hay một hành động khác?

Một bộ điều khiển lập tức tăng khó sau một lần thắng rồi giảm sau một lần thua dễ tạo cấu hình dao động. Giữ cấu hình trong một khối và yêu cầu thêm bằng chứng trước khi đổi là một lựa chọn để hạn chế vấn đề đó; đổi lại, hệ thống phản ứng chậm hơn. Ngưỡng và độ dài khối vẫn phải được thử với nội dung cụ thể.

Trong thi đấu nhiều người, thay luật riêng cho từng người còn chạm tới đối xứng, xếp hạng và cam kết công bằng của chế độ. Không mang nguyên một chính sách hỗ trợ cá nhân của chơi đơn sang thi đấu mà không đặc tả lại các điều kiện ấy.

## 6. Ví dụ hoàn chỉnh: phòng thử luật “Cửa Tín Hiệu”

### 6.1. Câu hỏi và hợp đồng của nguyên mẫu

Nhóm đang kiểm tra một cơ chế đơn giản: đợi tín hiệu `MỞ`, sau đó xác nhận trong một khoảng thời gian. Mục tiêu là người chơi phân biệt được chờ và hành động, có thể giải thích vì sao một lượt không qua, rồi tự chọn xem họ muốn thử cửa sổ rộng hay hẹp hơn.

Đây là nguyên mẫu luật độc lập với engine và **dữ liệu minh họa do bài học tự đặt**. Chương trình chạy trong Node để tái hiện dấu vết. Nó không có renderer, không ghi nhận người chơi thật và không chứng minh preset nào tạo trải nghiệm hấp dẫn.

| Thành phần | Quy định |
| --- | --- |
| Một khối | 5 lượt có kết quả, cùng preset |
| Bắt đầu lượt | `arm` tạo mã lượt hoạt động mới và mốc sớm nhất được phát tín hiệu |
| Tín hiệu | Adapter phát `show` khi thông báo thực sự được đưa vào trạng thái hiển thị của nó |
| Xác nhận trước tín hiệu | `early`, lượt kết thúc không qua |
| Xác nhận sau tín hiệu | Qua khi `0 <= now - openAt <= windowMs` |
| Sau hạn | Xác nhận là `late`; không có xác nhận mà `tick` vượt hạn là `timeout` |
| Đúng hạn | Chấp nhận ở đúng `deadline`; chỉ timeout khi `now > deadline` |
| Đã kết thúc lượt | Chỉ `arm` rõ ràng mới bắt đầu lượt kế, không tự nối một lần bấm thành hai lượt |
| Gián đoạn | `cancel` hủy lượt hoạt động, tăng bộ đếm hủy, không thêm thất bại; báo cáo vẫn hiện số lần hủy |
| Callback cũ | `show`, `hit`, `tick`, `cancel` phải mang đúng token của lượt hoạt động |
| Cấu hình | Giữ cố định đến hết khối; đề nghị đổi không tự áp dụng |

Ba preset phục vụ **phép thử của bài**, không phải chuẩn thời gian phản hồi:

| Mã | Cửa sổ | Mô tả hiển thị dự kiến |
| --- | ---: | --- |
| `wide` | 1.800 ms | Đợi tín hiệu rồi xác nhận trong cửa sổ rộng |
| `standard` | 1.200 ms | Cùng luật, thời gian xác nhận ngắn hơn |
| `short` | 800 ms | Cùng luật, cần hoàn tất xác nhận trong cửa sổ ngắn |

Thời gian đợi trước tín hiệu thay theo một dãy cố định để tái hiện: `900, 1.300, 1.100, 1.600, 1.000` ms. Dãy này không phải nguồn ngẫu nhiên và sẽ được người chơi học nếu dùng lặp lại. Muốn đo việc đọc tín hiệu thay vì ghi nhớ dãy, cần thiết kế bộ tình huống khác và ghi rõ cách phân phối chúng trong phép thử thật.

### 6.2. Mã JavaScript tự chứa

Lưu đoạn mã thành `cua-tin-hieu.cjs` rồi chạy `node cua-tin-hieu.cjs`. Chỉ cần Node.js hỗ trợ các tính năng JavaScript được dùng, không cần cài gói ngoài. `now` là thời gian mô phỏng tính bằng mili giây; nguồn thời gian thực thuộc adapter của engine.

```javascript
"use strict";

const PROFILES = Object.freeze([
  Object.freeze({ id: "wide", windowMs: 1800 }),
  Object.freeze({ id: "standard", windowMs: 1200 }),
  Object.freeze({ id: "short", windowMs: 800 })
]);
const DELAYS = Object.freeze([900, 1300, 1100, 1600, 1000]);

function createSession(id, profileId) {
  const profile = PROFILES.find(p => p.id === profileId);
  if (typeof id !== "string" || id.length === 0 || !profile) {
    throw new Error("Cần mã phiên và preset hợp lệ");
  }
  return {
    id, profileId, windowMs: profile.windowMs,
    phase: "idle", index: 0, token: 0, lastAt: 0,
    readyAt: null, openAt: null, deadline: null,
    rows: [], cancelled: 0
  };
}

function reduce(state, event) {
  if (!event || !Number.isFinite(event.now) ||
      event.now < state.lastAt || event.now < 0) {
    return state;
  }
  const now = event.now;
  if (state.phase === "complete") return state;

  if (event.type === "arm") {
    if (state.phase !== "idle") return state;
    return {
      ...state, phase: "waiting", token: state.token + 1,
      readyAt: now + DELAYS[state.index], lastAt: now,
      openAt: null, deadline: null
    };
  }

  const active = state.phase === "waiting" || state.phase === "open";
  if (!active || event.token !== state.token) return state;

  if (event.type === "cancel") {
    return {
      ...state, phase: "idle", cancelled: state.cancelled + 1,
      readyAt: null, openAt: null, deadline: null, lastAt: now
    };
  }

  if (event.type === "show") {
    if (state.phase !== "waiting" || now < state.readyAt) return state;
    return {
      ...state, phase: "open", openAt: now,
      deadline: now + state.windowMs, lastAt: now
    };
  }

  let outcome = null;
  if (event.type === "hit") {
    if (state.phase === "waiting") outcome = "early";
    if (state.phase === "open") {
      outcome = now <= state.deadline ? "hit" : "late";
    }
  }
  if (event.type === "tick" && state.phase === "open" &&
      now > state.deadline) {
    outcome = "timeout";
  }
  if (outcome === null) return state;

  const row = {
    round: state.index + 1, token: state.token,
    profileId: state.profileId, windowMs: state.windowMs,
    outcome,
    elapsedMs: state.openAt === null ? null : now - state.openAt
  };
  const index = state.index + 1;
  return {
    ...state, index, rows: [...state.rows, row], lastAt: now,
    phase: index === DELAYS.length ? "complete" : "idle",
    readyAt: null, openAt: null, deadline: null
  };
}

function summarize(state) {
  const counts = { hit: 0, early: 0, late: 0, timeout: 0 };
  for (const row of state.rows) counts[row.outcome] += 1;
  return {
    id: state.id, profileId: state.profileId,
    completed: state.phase === "complete",
    played: state.rows.length, planned: DELAYS.length,
    cancelled: state.cancelled, ...counts
  };
}

function recommend(blocks, observation) {
  const hold = reason => ({ action: "hold", reason });
  if (!Array.isArray(blocks) || blocks.length !== 2) {
    return hold("Cần đúng hai khối để dùng quy tắc minh họa");
  }
  const [a, b] = blocks.map(summarize);
  if (a.id === b.id || !a.completed || !b.completed ||
      a.profileId !== b.profileId || a.cancelled || b.cancelled) {
    return hold("Khối chưa so sánh được; kiểm tra cấu hình và gián đoạn");
  }
  if (!observation || observation.understood !== true) {
    return hold("Kiểm tra cách hiểu luật trước khi đổi thời gian");
  }
  if (observation.barrier !== "none") {
    return hold("Kiểm tra rào cản giao diện hoặc thiết bị trước");
  }
  const level = PROFILES.findIndex(p => p.id === a.profileId);
  const hit = a.hit + b.hit;
  let next = level;
  if (hit <= 4 && observation.feeling === "too-hard") next -= 1;
  if (hit >= 8 && observation.feeling === "too-easy") next += 1;
  next = Math.max(0, Math.min(PROFILES.length - 1, next));
  if (next === level) return hold("Giữ preset; chưa có đề nghị đổi mức");
  return {
    action: "offer", from: PROFILES[level].id,
    to: PROFILES[next].id, hit, played: a.played + b.played,
    reason: "Chỉ là đề nghị giữa các khối; người chơi được từ chối"
  };
}

function replay(id, profileId, responses) {
  if (!Array.isArray(responses) || responses.length !== DELAYS.length) {
    throw new Error("Mỗi bản phát lại cần đúng năm đáp ứng");
  }
  let state = createSession(id, profileId);
  let clock = 0;
  for (const response of responses) {
    state = reduce(state, { type: "arm", now: clock });
    const token = state.token;
    if (response === "early") {
      clock += 100;
      state = reduce(state, { type: "hit", token, now: clock });
    } else {
      clock = state.readyAt;
      state = reduce(state, { type: "show", token, now: clock });
      if (response === null) {
        clock += state.windowMs + 1;
        state = reduce(state, { type: "tick", token, now: clock });
      } else {
        if (!Number.isFinite(response) || response < 0) {
          throw new Error("Đáp ứng phải là số không âm, null hoặc early");
        }
        clock += response;
        state = reduce(state, { type: "hit", token, now: clock });
      }
    }
    clock += 500;
  }
  return state;
}

const traceA = [350, 600, 1300, 1700, "early"];
const traceB = [1100, 1210, null, 250, "early"];
const a = replay("A", "standard", traceA);
const b = replay("B", "standard", traceB);
const wideA = replay("A-counterfactual", "wide", traceA);
const wideB = replay("B-counterfactual", "wide", traceB);

console.table([a, b, wideA, wideB].map(summarize));
console.log(recommend([a, b], {
  understood: true, barrier: "none", feeling: "too-hard"
}));

function check(condition, label) {
  if (!condition) throw new Error("FAIL: " + label);
}
check(a.phase === "complete" && a.rows.length === 5, "đủ năm lượt");
check(summarize(a).hit + summarize(b).hit === 4, "4/10 standard");
check(summarize(wideA).hit + summarize(wideB).hit === 7, "7/10 wide");
check(recommend([a, b], {
  understood: false, barrier: "none", feeling: "too-hard"
}).action === "hold", "không chữa thiếu luật bằng thời gian");
check(recommend([a, a], {
  understood: true, barrier: "none", feeling: "too-hard"
}).action === "hold", "không đếm lặp cùng một khối");
console.log("PASS: mô hình và dữ liệu minh họa");
```

### 6.3. Đọc kết quả đúng phạm vi

Chương trình tạo bốn hàng tổng hợp với các kết quả chính:

| Dấu vết | Preset | Qua | Sớm | Muộn | Không có lệnh |
| --- | --- | ---: | ---: | ---: | ---: |
| A | `standard` | 2 | 1 | 2 | 0 |
| B | `standard` | 2 | 1 | 1 | 1 |
| A phát lại đối chiếu | `wide` | 4 | 1 | 0 | 0 |
| B phát lại đối chiếu | `wide` | 3 | 1 | 0 | 1 |

Với hai khối A/B, quy tắc minh họa đề nghị `standard → wide` khi phiếu quan sát nói người thử hiểu luật, chưa ghi nhận rào cản và muốn nới thời gian. Quy tắc dùng `4/10` và `8/10` chỉ để minh họa cách kết hợp tín hiệu; **đó không phải ngưỡng tối ưu hoặc cách phân loại trình độ**.

Các dấu vết `wide` cố ý dùng lại cùng đáp ứng để đối chiếu luật chấp nhận. `4/10 → 7/10` chứng minh rằng cửa sổ rộng nhận thêm ba lệnh trong bộ dữ liệu này. Nó **không** chứng minh người chơi thực đã tiến bộ, vui hơn hoặc sẽ tạo cùng dấu vết khi biết preset mới. Kết luận về trải nghiệm cần một phiên thử có người, hướng dẫn và thứ tự điều kiện được ghi lại.

Nới thời gian không sửa hai lần bấm trước tín hiệu và một lần không có lệnh. Những dòng đó vẫn tồn tại để nhóm đặt câu hỏi tiếp. Nếu cứ gộp thành “sáu lần thua”, nhóm dễ nới cửa sổ quá nhiều mà không kiểm tra việc người chơi đã hiểu khi nào được hành động.

### 6.4. Những lựa chọn thiết kế quan trọng

1. **Giữ nguyên luật và chỉ đổi cửa sổ.** Điều cần học vẫn là đợi tín hiệu rồi xác nhận. Khi đối chiếu, số lượt, loại đầu vào và dãy chờ không tự đổi theo preset.
2. **Tách thời điểm có thể phát tín hiệu và thời điểm đã phát.** `readyAt` không tự làm cổng mở. Nếu adapter chưa đưa tín hiệu vào trạng thái hiển thị, không được lấy mốc lịch hẹn làm bằng chứng người chơi đã thấy tín hiệu.
3. **Một nơi xác nhận kết quả.** `reduce` quyết định qua, sớm, muộn hoặc timeout trước khi trình bày. Âm thanh và hoạt ảnh đọc kết quả; callback kết thúc hoạt ảnh không được chấm thêm lượt.
4. **Token cho từng lần mở lượt.** Hủy rồi bắt đầu lại vẫn tạo token mới, dù số thứ tự lượt chưa tăng. Callback của lượt đã hủy không thể mở hoặc kết thúc lượt mới.
5. **Đề nghị khác với thay đổi.** `recommend` không sửa phiên và không tự giảm thời gian của người vừa làm tốt. UI ngoài mô hình phải hỏi và chỉ tạo phiên mới sau lựa chọn của người chơi.

### 6.5. Biên, gián đoạn và giới hạn kỹ thuật

- Bấm tại `openAt` và đúng `deadline` được chấp nhận theo luật. `tick` ở đúng hạn chưa tạo timeout; bấm ở `deadline + 1` là muộn.
- Hai `hit` không thể tạo hai kết quả cho cùng một lượt: sau lệnh đầu, trạng thái không còn hoạt động. Muốn thử lượt tiếp phải `arm` lại.
- Sau `cancel`, khối vẫn cần đủ năm lượt có kết quả, nhưng `cancelled` tăng. Chính sách minh họa giữ cấu hình nếu có gián đoạn thay vì coi các lượt còn lại là phép đo sạch.
- Timestamp không hữu hạn, âm hoặc nhỏ hơn `lastAt` của lần cập nhật được chấp nhận gần nhất bị bỏ qua; token không khớp cũng vậy. Adapter phải chuyển sự kiện theo thứ tự của cùng một đồng hồ, không phát lại đầu vào lịch sử sau một `tick` không làm đổi trạng thái. Đây là kiểm soát đầu vào của mô hình cục bộ, không phải cơ chế chống gian lận hay xác thực mạng.
- Trong adapter thật, chọn một đồng hồ nhất quán. Với trình duyệt, `performance.now()` cung cấp mốc tương đối đơn điệu phù hợp cho khoảng thời gian ngắn; không trộn trực tiếp nó với timestamp epoch của `Date.now()`. [MDN — Performance.now()](https://developer.mozilla.org/en-US/docs/Web/API/Performance/now).
- Thời điểm cập nhật giao diện không đồng nghĩa thời điểm ánh sáng tới mắt hay đầu vào rời thiết bị. Mô hình không đo độ trễ toàn đường truyền, nên không dùng `elapsedMs` như kết quả kiểm tra phản xạ con người.
- Khi trang bị ẩn, vòng vẽ và timer có thể bị hạn chế. Adapter có thể dùng `visibilitychange` để hủy lượt có ghi nhận rồi cho bắt đầu lại; không coi việc người chơi chuyển tab là một lần thất bại thao tác. [MDN — Page Visibility API](https://developer.mozilla.org/en-US/docs/Web/API/Page_Visibility_API).
- Bộ ghi của ví dụ giữ dữ liệu trong bộ nhớ, không lưu tệp, gửi máy chủ hoặc đặt tên người chơi. Đóng chương trình là mất dữ liệu; một công cụ thử thực phải quyết định rõ việc lưu, sự đồng ý và thời hạn giữ dữ liệu trước khi bổ sung.

## 7. Từ nguyên mẫu luật đến quyết định cân bằng

Một vòng thử với người chơi có thể dùng hai khối cùng cấu hình trước khi đề nghị đổi. Tuy nhiên, số `2 × 5` trong ví dụ chỉ tạo dữ liệu đủ chạy quy tắc minh họa; không tạo kết luận thống kê về một nhóm người.

Mẫu kế hoạch cho phiên thử:

| Bước | Đầu ra cần giữ | Điều không tự suy diễn |
| --- | --- | --- |
| Giải thích và cho thử không chấm | Người thử diễn đạt lại được khi nào được bấm | Đọc xong hướng dẫn là chắc đã hiểu |
| Chạy khối A/B theo lựa chọn hiện tại | Dấu vết, cấu hình, trợ giúp và gián đoạn | Tổng qua phản ánh toàn bộ năng lực |
| Xem một lượt cụ thể với người thử | Ý định và điều họ nhận thấy | Mọi bấm sớm có cùng nguyên nhân |
| Đề nghị một thay đổi có mô tả | Người thử chấp nhận, từ chối hoặc chọn mức khác | Bấm “tiếp” là đồng ý cho đổi luật ngầm |
| Chạy khối đối chiếu | Dữ liệu mới và câu trả lời sau thử | Kết quả sau tốt hơn chỉ do cửa sổ, không do luyện tập |
| Chốt phạm vi kết luận | Điều chỉnh nào giúp vấn đề nào trong điều kiện đã thử | Một phép thử nhỏ đại diện mọi thiết bị và mọi người chơi |

Nếu cần so sánh hai preset trong nghiên cứu thiết kế, lưu ý tác động học thứ tự: người chơi có thể tốt hơn ở cấu hình thứ hai vì vừa luyện. Có thể thay thứ tự điều kiện giữa người thử hoặc dùng tình huống tương đương đã chuẩn bị. Cách nào cũng cần ghi rõ; không biến bài mô phỏng thành một kết luận thực nghiệm chưa diễn ra.

Một quyết định hữu ích phải gắn với vấn đề cụ thể. Ví dụ: “Giữ preset rộng là một lựa chọn cho cơ chế này; sửa hướng dẫn tín hiệu để người chơi phân biệt trạng thái chờ trước khi thử lại” có thể phù hợp hơn “mọi màn giảm khó 30%”. Mức phần trăm của một tham số không tương đương mức phần trăm của trải nghiệm.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hệ quả trong dự án | Cách thay thế |
| --- | --- | --- |
| Chỉ nhìn tỷ lệ thắng chung | Không biết lỗi nhận biết, thao tác hay luật | Ghi loại kết quả và xem một dấu vết cụ thể trước khi đổi |
| Người thắng nhiều phải được tăng khó ngay | Hệ thống có thể chống lại lựa chọn thư giãn của người chơi | Đề nghị đổi có mô tả và quyền giữ cấu hình |
| Giảm máu đối tượng là cách duy nhất làm dễ | Có thể giảm thời gian lặp mà vẫn giữ rào cản thao tác | Phân rã từng yêu cầu rồi chọn tham số đúng chỗ |
| Bỏ lượt hủy mà không báo | Mẫu số có vẻ sạch nhưng thiếu các lần gián đoạn | Lưu số lượt hủy, lý do và quy tắc thử lại |
| Đổi cửa sổ, tín hiệu và phạt cùng lúc | Không biết thay đổi nào tạo khác biệt | Tách giả thuyết, giữ bản dựng và các yếu tố đối chiếu rõ ràng |
| Bấm muộn chứng minh kỹ năng thấp | Dễ bỏ qua thiết bị, hướng dẫn và khả năng tiếp cận | Hỏi người chơi đã thấy gì, kiểm tra đường đầu vào và điều kiện thử |
| Có hỗ trợ nghĩa là không còn thử thách | Có thể cắt bỏ nhóm người chơi trước khi họ tiếp cận lựa chọn cốt lõi | Mô tả hỗ trợ thay yêu cầu nào và vẫn giữ lựa chọn nào |
| Mô phỏng chạy đúng nghĩa là cảm giác đã cân bằng | Bỏ qua nhịp, khả năng đọc, mệt mỏi và mong muốn của người chơi | Dùng mã để kiểm tra luật, dùng chơi thử để kiểm tra trải nghiệm |

## Bài thực hành

### Bài 1. Cùng tổng kết quả, khác loại khó khăn

Hai người thử hoàn thành khối 5 lượt ở cửa sổ 1.200 ms, cùng được cung cấp một bản hướng dẫn và dùng cùng loại thiết bị:

- A: `early, early, hit, hit, late`.
- B: `late, late, hit, hit, timeout`.

Cả hai nói muốn hiểu điều gì làm lượt không qua, chưa yêu cầu một mức khác. Hãy ghi tỷ lệ qua của từng người, đề xuất hai giả thuyết phân biệt được cho mỗi dấu vết và một câu hỏi quan sát trước khi thay tham số. Nêu vì sao không nên lập tức áp dụng cùng một đề nghị cho cả hai.

### Bài 2. Đúng hạn, callback cũ và lượt hủy

Tạo phiên `T`, preset `standard`:

1. `arm` tại `0`; token đầu là `1`.
2. `show` tại `900`, token `1`.
3. `tick` tại `2.100`, token `1`.
4. `hit` tại `2.100`, token `1`.
5. `arm` tại `2.500`, token mới `2`.
6. `cancel` tại `2.600`, token `2`.
7. `arm` tại `2.700`, token mới `3`.
8. `show` tại `4.000`, nhưng callback mang token `2`.
9. `show` tại `4.000`, token `3`.
10. `hit` tại `5.201`, token `3`.

Lập bảng phase, số dòng kết quả và bộ đếm hủy sau từng bước; ghi kết quả của hai lượt có kết quả. Giải thích tại sao bước 8 không được mở cổng mới. Không thay đổi quy tắc nhận đúng hạn.

### Bài 3. Đề nghị không phải tự động áp dụng

Dùng hai khối A/B của mã mẫu, không đổi dấu vết. Xét độc lập ba phiếu:

- P1: hiểu luật; `barrier: "none"`; `feeling: "too-hard"`.
- P2: hiểu luật; `barrier: "input-device"`; `feeling: "too-hard"`.
- P3: chưa hiểu luật; `barrier: "none"`; `feeling: "too-hard"`.

Dự đoán hành động của `recommend` và giải thích bước tiếp theo của người thiết kế cho mỗi phiếu. Sau P1, nếu người chơi từ chối, mô hình phiên A/B có được đổi cấu hình hay mất tiến độ không?

### Bài 4. Lập phép thử mà không biến hỗ trợ thành một mức ép buộc

Nguyên mẫu giả định “Vườn Tín Hiệu” yêu cầu đợi đèn mở rồi gửi một hạt. Cả ba cấu hình giữ nguyên một nút xác nhận, quy tắc bấm sớm và số lượt. K0 chỉ dùng đèn màu với cửa sổ 900 ms; K1 thêm chữ “MỞ” cùng hình dạng phân biệt và vẫn 900 ms; K2 giữ tín hiệu của K1 nhưng nới lên 1.500 ms. Hai người thử dùng cùng loại thiết bị, không được trợ giúp trong khối, không có lượt hủy; mỗi người luôn chạy theo thứ tự K0 → K1 → K2.

| Người thử | K0 | K1 | K2 | Ghi nhận sau K1 |
| --- | ---: | ---: | ---: | --- |
| P01 | 2/5 | 4/5 | 5/5 | Diễn đạt đúng luật, muốn thêm thời gian để thử |
| P02 | 1/5 | 3/5 | 4/5 | Diễn đạt đúng luật, muốn giữ 900 ms |

Tính tỷ lệ qua gộp của từng cấu hình và nêu đúng mẫu số. Viết một kết luận mà bảng thực sự hỗ trợ, hai điều chưa thể kết luận, rồi đề xuất phép thử tiếp theo chỉ thay một yếu tố và giảm ảnh hưởng của thứ tự. Cuối cùng, ghi quyết định cấu hình riêng cho P01/P02 khi chỉ thử chơi đơn không xếp hạng; không được dùng tỷ lệ qua để xóa lựa chọn của họ.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Cả A và B đều đạt `2/5 = 40%` trong đúng khối được mô tả. Với A, có thể họ chưa phân biệt tín hiệu với giai đoạn chờ, hoặc đã hiểu nhưng đang đoán nhịp để bấm trước. Hỏi “Ở lần bấm đầu này bạn đang đợi dấu hiệu nào, và bạn nghĩ cổng đã mở chưa?” rồi đối chiếu lời trả lời với trạng thái và tín hiệu thực tế. Với B, có thể họ cần thời gian thao tác dài hơn, hoặc nhận biết tín hiệu muộn do vị trí/cách trình bày; timeout cũng có thể là chủ động không hành động hoặc gián đoạn chưa ghi. Hỏi “Bạn thấy tín hiệu lúc nào, định bấm ở thời điểm nào và có điều gì cản thao tác không?”. Dữ kiện chưa xác nhận nguyên nhân và hai người chưa chọn đổi mức. Một cửa sổ rộng có thể nhận thêm lệnh muộn nhưng không tự sửa việc bấm trước tín hiệu; phải kiểm tra giả thuyết trước khi đề nghị chung.

**Bài 2.** Mốc hạn của lượt đầu là `900 + 1.200 = 2.100`. `tick` đúng hạn không kết thúc nên `hit` đúng hạn vẫn qua.

| Bước | Phase sau xử lý | Số dòng | Số lượt hủy | Ghi chú |
| --- | --- | ---: | ---: | --- |
| 1 | `waiting` | 0 | 0 | Token 1 |
| 2 | `open` | 0 | 0 | Hạn 2.100 |
| 3 | `open` | 0 | 0 | Chưa vượt hạn |
| 4 | `idle` | 1 | 0 | `hit`, elapsed 1.200 |
| 5 | `waiting` | 1 | 0 | Token 2, vẫn là lượt kết quả thứ hai |
| 6 | `idle` | 1 | 1 | Hủy không thêm một dòng thất bại |
| 7 | `waiting` | 1 | 1 | Token 3; readyAt = 2.700 + 1.300 = 4.000 |
| 8 | `waiting` | 1 | 1 | Token cũ, giữ nguyên trạng thái |
| 9 | `open` | 1 | 1 | Hạn 5.200 |
| 10 | `idle` | 2 | 1 | `late`, elapsed 1.201 |

Token nhận diện một lần kích hoạt, không chỉ số thứ tự lượt. Vì hủy không tăng số thứ tự có kết quả, chỉ dùng số thứ tự sẽ không đủ phân biệt callback trước và sau lần hủy.

**Bài 3.** P1 trả `offer`, từ `standard` sang `wide`, dựa trên `4/10` và mong muốn nới thời gian theo quy tắc minh họa. Bước tiếp theo là trình bày đề nghị để người chơi chọn; không sửa lại kết quả quá khứ. P2 trả `hold` để kiểm tra rào cản thiết bị, không kết luận mọi thất bại đều do cửa sổ. P3 trả `hold` để kiểm tra cách hiểu; có thể tổ chức lại bước hướng dẫn không chấm. Nếu P1 bị từ chối, giữ cấu hình hiện tại. Hàm `recommend` chỉ tạo đối tượng kết quả, không sửa phiên hoặc xóa tiến độ; việc chuyển preset chỉ xảy ra ở phiên mới theo lựa chọn rõ ràng.

**Bài 4.** Mỗi cấu hình có hai khối đã hoàn tất, tổng 10 lượt: K0 = `(2 + 1)/10 = 30%`, K1 = `(4 + 3)/10 = 70%`, K2 = `(5 + 4)/10 = 90%`. Mỗi người và khối vẫn phải giữ riêng khi điều tra kiểu lỗi; không biến 10 lượt thành 10 người độc lập. Bảng hỗ trợ nhận xét mô tả: trong đúng các lượt đã ghi, số lượt qua tăng từ K0 tới K2 và sau K1 hai người đều diễn đạt được luật. Nó chưa chứng minh tín hiệu mới là nguyên nhân duy nhất của chênh lệch K0/K1, vì người chơi đã luyện trước khi gặp K1; cũng chưa chứng minh 90% tạo trải nghiệm mong muốn hay là ngưỡng thích hợp cho mọi người.

Một kế hoạch tiếp theo hợp lệ là so sánh K1 và K2: giữ tín hiệu chữ/hình, thiết bị, luật, cách hướng dẫn và số lượt, chỉ đổi cửa sổ 900/1.500 ms. Chuẩn bị hai bộ tình huống tương đương thay vì lặp nguyên dãy đã thuộc; cho một nhóm thử K1 trước, nhóm khác thử K2 trước, đồng thời ghi thứ tự, trợ giúp và gián đoạn. Đối trọng thứ tự giảm một nguồn lệch nhưng không tự biến mẫu nhỏ thành kết luận nhân quả chắc chắn. Hỏi từng người về thời gian họ muốn thử và xem dấu vết cụ thể; không chỉ chọn bản có tỷ lệ cao nhất.

Với P01, trình bày tác động của cửa sổ 1.500 ms và cho thử nếu họ chấp nhận, từ ranh giới khối đã chốt. Với P02, giữ 900 ms như họ muốn và vẫn cho đổi về sau. Không xóa kết quả hay tiến độ để ép chọn lại. Đây là lựa chọn chơi đơn không xếp hạng; nếu chuyển sang thi đấu, phải đặc tả lại cam kết luật và cách so sánh thay vì mặc định áp dụng cấu hình riêng này.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai người cùng đạt 40% chưa chắc gặp cùng một loại thử thách?
2. Rút ngắn đoạn phải chơi lại sau một lần nhảy trượt khác gì với nới cửa sổ nhận nhảy?
3. Vì sao mô hình không dùng riêng `readyAt` để quyết định một lần bấm đã xảy ra sau tín hiệu?
4. Vì sao chính sách minh họa giữ cấu hình nếu một trong hai khối có lượt hủy, dù vẫn có đủ năm kết quả?
5. Phát lại cùng dấu vết ở cửa sổ rộng cho kết quả 7/10 thay vì 4/10 chứng minh điều gì và không chứng minh điều gì?
6. Khi một người thắng liên tục nhưng muốn giữ mức hiện tại, điều gì sai nếu hệ thống tự rút ngắn thời gian?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Tỷ lệ gộp không phân biệt bấm sớm, muộn, bỏ lỡ tín hiệu hay chủ động thử luật. Phải xem kiểu lỗi, điều kiện và lời giải thích của từng người trước khi chọn giả thuyết; cùng tỷ lệ không tạo bằng chứng về cùng nguyên nhân.
2. Giảm đoạn chơi lại làm giảm chi phí thất bại và giúp thực hành nhanh hơn; nó không nhất thiết đổi yêu cầu định thời của cú nhảy. Nới cửa sổ đổi miền đầu vào được luật chấp nhận, nên tác động trực tiếp đến yêu cầu thao tác. Chọn theo vấn đề muốn giải, không dùng hai thay đổi như một phép đo giống nhau.
3. `readyAt` là thời điểm sớm nhất adapter được phát tín hiệu, chưa xác nhận tín hiệu đã được đưa vào trạng thái hiển thị. `show` hợp lệ mới đặt `openAt` và hạn nhận. Cách tách này tránh gọi một lệnh trước thông báo thực tế là “qua”, nhưng vẫn không đo được lúc ánh sáng thật tới mắt.
4. Đủ năm kết quả không xóa việc phiên bị gián đoạn. Lượt hủy có thể làm đổi cơ hội luyện, nghỉ hoặc điều kiện thử; chính sách giữ cấu hình để điều tra trước thay vì dùng tổng kết như một phép đo sạch. Đây là hàng rào của ví dụ, không phải lệnh xóa các dòng hoặc quy định thống kê dùng cho mọi nghiên cứu.
5. Nó chứng minh cửa sổ 1.800 ms chấp nhận thêm ba lệnh trong bộ dữ liệu cố định ấy. Nó chưa chứng minh người chơi thật tiến bộ, thích hơn hay sẽ phản ứng y hệt khi biết cấu hình mới. Cần dữ liệu chơi thử thực để trả lời những câu hỏi về trải nghiệm.
6. Thắng là một tín hiệu về thực hiện trong điều kiện đã thử, không phải sự đồng ý đổi trải nghiệm. Tự rút ngắn có thể chống lại mục tiêu thư giãn hoặc làm người chơi mất quyền dự đoán luật. Có thể đề nghị và mô tả rõ thay đổi giữa các khối, nhưng phải giữ cấu hình nếu họ từ chối theo cam kết của chế độ.

</details>

## Checklist nghiệm thu cân bằng thử thách

- [ ] Ghi rõ mục tiêu trải nghiệm cùng quyết định cốt lõi phải được giữ khi thêm hỗ trợ.
- [ ] Tách yêu cầu nhận biết, thao tác, suy luận và nguồn lực bằng ví dụ của cơ chế đang thử.
- [ ] Ghi bản dựng, giá trị tham số, thiết bị và cách hướng dẫn cho từng khối, không chỉ tên preset.
- [ ] Có bước kiểm tra người thử diễn đạt lại luật trước khi dùng kết quả để đề nghị đổi thời gian.
- [ ] Nhật ký phân biệt bấm sớm, qua, muộn, không có lệnh và số lượt hủy; mẫu số thể hiện khối chưa xong.
- [ ] Ca kiểm tra xác nhận bấm đúng hạn được nhận, còn timeout chỉ xảy ra sau hạn theo hợp đồng đã viết.
- [ ] Callback sai token và lệnh sau kết thúc không tạo thêm một kết quả cho lượt cũ.
- [ ] Chỉ dùng hai khối độc lập, cùng preset và không gián đoạn cho chính sách minh họa; khối trùng hoặc thiếu phải giữ cấu hình.
- [ ] Đề nghị đổi chỉ xuất hiện tại ranh giới đã chốt; từ chối không đổi phiên, xóa kết quả hoặc mất tiến độ.
- [ ] Nhãn tùy chọn mô tả tác động thực tế và không chế giễu mức người chơi chọn.
- [ ] Kết luận tách phép kiểm tra luật bằng mô phỏng khỏi bằng chứng trải nghiệm từ chơi thử; ghi ảnh hưởng của thứ tự và hỗ trợ.

## Ghi nhớ khi chuẩn bị một vòng thử

- Mô tả thử thách bằng yêu cầu cụ thể; mô tả năng lực bằng hành vi trong điều kiện đã quan sát, không gắn nhãn cố định cho con người.
- Kiểm tra việc đọc luật và khả năng thao tác trước khi quy mọi thất bại cho độ khó.
- Chỉ số có mẫu số và phạm vi; lời báo cáo có bối cảnh; cả hai cần được đối chiếu.
- Một cấu hình dễ hơn có thể giữ nguyên quyết định cốt lõi trong khi bỏ một rào cản không cần thiết.
- Mã đúng bảo vệ luật chấp nhận. Cân bằng trải nghiệm còn cần người chơi, câu hỏi tốt và các vòng điều chỉnh có kiểm chứng.

## Tài liệu tham khảo

- [XBOX Accessibility Guideline 108 — Difficulty options](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options): tra cấu hình nhiều mức, hỗ trợ theo cơ chế, khả năng thay đổi và mô tả lựa chọn tôn trọng. Các ngưỡng và preset của bài là giả định riêng.
- [Game Accessibility Guidelines — Offer a wide choice of difficulty levels](https://gameaccessibilityguidelines.com/offer-a-wide-choice-of-difficulty-levels/): đối chiếu khoảng lựa chọn và cách gọi tên; không dùng nhãn thấp để hạ thấp người chơi.
- [MDN — Performance.now()](https://developer.mozilla.org/en-US/docs/Web/API/Performance/now): tra nguồn timestamp tương đối đơn điệu dùng cho khoảng thời gian ngắn; không coi nó là phép đo độ trễ toàn đường đầu vào–hiển thị.
- [MDN — Page Visibility API](https://developer.mozilla.org/en-US/docs/Web/API/Page_Visibility_API): tra trạng thái hiển thị và các hạn chế của timer/vòng vẽ khi trang ở nền để xử lý lượt thử bị gián đoạn.
