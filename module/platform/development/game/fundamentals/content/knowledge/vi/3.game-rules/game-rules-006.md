# Thiết kế lựa chọn có ý nghĩa và đánh đổi giữa các phương án

> **Trọng tâm bài học:** nối phương án, hệ quả và bối cảnh để xác định người chơi được lợi gì, phải từ bỏ gì và có thể chủ động ưu tiên điều nào. **Nguyên tắc cốt lõi:** khác biệt phải liên quan tới mục tiêu, thông tin phải đủ cho ý định có cơ sở, còn luật và phản hồi phải thực thi đúng cam kết; nhiều nút bấm không tự tạo lựa chọn có ý nghĩa.

## Mục tiêu học tập

- Phân biệt thao tác, lựa chọn khả thi và lựa chọn có ý nghĩa bằng ví dụ cụ thể.
- Mô tả một đánh đổi bằng lợi ích, chi phí cơ hội, thời điểm nhận hệ quả và thông tin sẵn có.
- Kiểm tra phương án trội trong một trạng thái mà không nhầm cân bằng với tỷ lệ chọn bằng nhau.
- Thiết kế hai phương án có đường hoàn tất khác nhau và thể hiện được sự khác biệt đó trong luật lẫn phản hồi.
- Lập kế hoạch quan sát để phân biệt quyết định có chủ đích với việc bấm theo nhãn, theo thứ tự hoặc vì không hiểu giao diện.

## 1. Từ thao tác đến quyết định có ý nghĩa

Nhấn phím trái là một thao tác. Chọn đi trái để tới chỗ nấp thay vì đi phải để lấy vật phẩm là một quyết định. Quyết định trở nên đáng chú ý khi người chơi hiểu được khác biệt liên quan tới mục tiêu của mình, có quyền thực hiện một phương án và nhận được hệ quả tương ứng.

Trong bài này, dùng một **mô hình làm việc để rà soát thiết kế**, không phải định nghĩa duy nhất áp dụng cho mọi thể loại:

1. Có ít nhất hai phương án mà người chơi nhận diện được trong tình huống đang xét.
2. Phương án tạo khác biệt về kết quả, tiến trình, cách thể hiện hoặc quan hệ mà người chơi có lý do quan tâm.
3. Người chơi có cơ sở hình thành ý định, dù chưa biết chắc kết quả cuối.
4. Hệ thống thực thi và truyền đạt hệ quả đủ rõ để người chơi nối được quyết định với kết quả.

Một trò chơi vẫn có thể có giá trị nhờ nhịp điệu, biểu diễn, khám phá hoặc cảm giác điều khiển mà không liên tục yêu cầu cân nhắc chiến thuật. Không cần biến mọi cú nhảy hay mọi đoạn hội thoại thành một bài toán tối ưu. Câu hỏi của người thiết kế là **ở đâu cần lựa chọn và lựa chọn ấy phục vụ trải nghiệm nào**, không phải làm cho tất cả thời điểm đều khó chọn.

### 1.1. Ba loại khác biệt không nên gộp

| Loại khác biệt | Ví dụ trong nguyên mẫu | Điều cần kiểm chứng |
| --- | --- | --- |
| Công cụ hoặc chiến thuật | Đi nhanh tốn pin; đi chậm giữ pin cho máy giao hàng | Các chi phí có thực sự đổi khả năng ở bước sau không? |
| Biểu đạt | Chọn cách nhân vật trả lời hoặc trang trí trạm theo sở thích | Hệ thống có phản hồi đúng điều người chơi muốn thể hiện không? |
| Kết quả hoặc nhánh tiến trình | Giúp một nhân vật làm mở một quan hệ, đóng một lịch trình khác | Có ghi nhận và thể hiện hệ quả ở thời điểm phù hợp không? |

Hai lựa chọn trang phục dùng cùng chỉ số không mặc nhiên là vô nghĩa. Chúng có thể phục vụ nhận diện, thẩm mỹ hoặc biểu đạt. Ngược lại, hai nút có thông số khác nhau vẫn có thể là một lựa chọn giả nếu người chơi không có cách thấy sự khác biệt, hoặc một nút luôn tốt hơn theo mọi tiêu chí họ quan tâm.

### 1.2. “Được chọn” khác với “được hứa sẽ chọn”

Nếu giao diện cho phép chọn nhánh B nhưng hệ thống âm thầm thực thi A, quyền tác động không tồn tại như mô tả. Nếu hai nhánh hội tụ về cùng điểm kết thúc nhưng để lại đối thoại, quan hệ hoặc trải nghiệm khác nhau, sự hội tụ đó không tự xóa mọi ý nghĩa của lựa chọn trước.

Vì vậy, khi rà một nhánh, đừng chỉ so sánh tên màn cuối. Hãy kiểm tra toàn bộ dấu vết liên quan: tài nguyên, trạng thái, đường đi, cách nhân vật phản hồi và điều người chơi tin mình đã làm.

## 2. Đánh đổi cần có thứ thực sự được và mất

**Đánh đổi** là việc đạt một lợi ích bằng cách chấp nhận chi phí, rủi ro hoặc từ bỏ cơ hội khác. Viết “mỗi phương án có ưu và nhược điểm” chưa đủ để lập trình hay kiểm thử. Cần biến câu đó thành quy tắc có thể đối chiếu.

| Thành phần của một lựa chọn | Câu hỏi cần trả lời | Ví dụ tự xây dựng |
| --- | --- | --- |
| Bối cảnh | Mục tiêu, trạng thái và hạn chế hiện tại là gì? | Còn 6 đơn vị pin và 8 đơn vị thời gian, phải mang một bộ cảm biến tới trạm |
| Tập phương án | Cụ thể người chơi có thể làm gì? | Đi đường ngắn hoặc đường tiết kiệm |
| Lợi ích | Phương án giúp ưu tiên điều gì? | Đường ngắn giữ nhiều thời gian cho bước giao hàng |
| Chi phí trực tiếp | Trừ hoặc khóa cái gì ngay lúc chọn? | Tốn 4 pin thay vì 1 pin |
| Chi phí cơ hội | Sau khi chọn, không còn làm được gì? | Có thể không còn đủ pin cho cách giao trực tiếp |
| Thời điểm hệ quả | Nhìn thấy tác động ngay hay ở bước sau? | Pin giảm ngay; một cách giao hàng bị khóa ở bước tiếp |
| Thông tin | Điều gì chắc chắn, chưa chắc chắn hoặc đang bị che? | Hiện rõ chi phí hai chặng; không có ngẫu nhiên trong bản học tập |
| Phản hồi | Làm sao biết luật đã thực thi? | Nhật ký ghi lựa chọn, chi phí và lượng còn lại |

### 2.1. Chi phí cơ hội không chỉ là giá tiền

Chi phí cơ hội có thể là một lượt hành động, một vị trí trên bàn, quyền ưu tiên, sự chú ý hoặc một cửa sổ thời gian. Trong game thời gian thực, chạy sang lấy một vật phẩm có thể không tốn điểm nào nhưng làm người chơi bỏ lỡ cơ hội bảo vệ mục tiêu. Trong game theo lượt, dùng một lượt chuẩn bị có thể khiến đối phương hành động trước.

Đừng thêm một đồng tiền mới chỉ để tạo cảm giác đánh đổi. Nếu hai loại tiền cùng tăng giảm theo một tỷ lệ cố định và luôn dùng cho cùng một thứ, việc theo dõi cả hai có thể chỉ tăng gánh nặng đọc giao diện. Chỉ tách tài nguyên khi sự tách đó tạo ra quyết định cần thiết hoặc giúp diễn đạt hệ thống rõ hơn.

### 2.2. Khác thời điểm có thể làm đổi giá trị

Một lợi ích nhỏ nhận ngay có thể mở đường cho hành động kế tiếp; một lợi ích lớn nhận sau có thể đến khi phiên đã kết thúc. Để thiết kế, phải nêu rõ thời điểm cập nhật, không chỉ tổng lượng cuối.

Ví dụ: phương án A trả 2 pin trước khi qua cửa, B trả 4 pin sau khi qua cửa; cửa cần ít nhất 2 pin để mở. Nếu người chơi đang có 0 pin, tổng phần thưởng lớn hơn của B không giúp họ qua được cửa. Nếu luật cho phép vay pin, kết luận lại khác. “B tốt hơn vì số lớn hơn” đã bỏ mất thứ tự và điều kiện sử dụng.

### 2.3. Không dùng đau đớn làm thước đo duy nhất

Một lựa chọn có thể rõ ràng, dễ đảo lại và vẫn có ý nghĩa trong việc thử một cách chơi. Mất nhiều tài nguyên không tự làm quyết định sâu sắc hơn. Chi phí quá lớn so với khả năng dự đoán có thể khiến người chơi không dám thử, hoặc học rằng nên đọc hướng dẫn bên ngoài trước khi chơi.

Thiết kế cần phù hợp mức cam kết: thử màu áo nên dễ thay; phân bổ một tài nguyên hiếm có thể cần xác nhận; quyết định nhánh truyện khó đảo lại cần tín hiệu phù hợp về mức quan trọng. Không cần tiết lộ mọi tình tiết để cho người chơi hiểu loại cam kết mình đang thực hiện.

## 3. Kiểm tra phương án trội theo đúng bối cảnh

Trong phạm vi bài học, gọi A **trội theo các tiêu chí đã chọn** so với B khi A không kém B ở mọi tiêu chí đó và tốt hơn ở ít nhất một tiêu chí. Khi dùng khái niệm này, luôn ghi rõ trạng thái, tập kết quả và tiêu chí; đừng coi đó là phán xét phổ quát cho mọi người chơi.

Xét một lần di chuyển độc lập, cả hai đường dẫn tới cùng vị trí và không có hệ quả khác:

| Phương án | Thời gian mất | Pin mất |
| --- | ---: | ---: |
| A | 2 | 1 |
| B | 4 | 2 |

Nếu mục tiêu duy nhất là giữ thời gian và pin, không có thông tin mới, phần thưởng hoặc khác biệt trải nghiệm nào khác, A trội B. Gọi B là “đường khám phá” trên nút bấm không sửa được luật. Cần hoặc bỏ phương án dư thừa, hoặc tạo khác biệt có thật như thêm một điểm quan sát có giá trị theo mục tiêu của game.

Đổi A thành mất 2 thời gian, 4 pin; đổi B thành mất 5 thời gian, 1 pin. Bây giờ mỗi đường giữ lại một loại nguồn lực khác nhau. Tuy nhiên, đó mới là **không trội về chi phí tức thời**, chưa chứng minh lựa chọn thú vị trong toàn phiên. Nếu mọi đoạn sau chỉ dùng thời gian mà không bao giờ dùng pin, một chiều đánh đổi có thể chỉ là trang trí.

### 3.1. Tính khả thi, tính trội và sở thích là ba việc khác nhau

- **Không khả thi:** trạng thái hiện tại không đủ tài nguyên, điều kiện hoặc quyền thực hiện.
- **Bị trội:** vẫn thực hiện được nhưng kém một phương án khác theo bộ tiêu chí đang xét.
- **Ít hợp sở thích:** có thể tốt theo một ưu tiên khác, nhưng không phải điều người chơi này muốn.

Một nút bị vô hiệu hóa vì thiếu pin không phải bằng chứng rằng mọi người đều không thích nó. Một lựa chọn ít được chọn cũng chưa chắc là lỗi nếu nó phục vụ một tình huống hiếm hoặc một phong cách chơi chủ đích. Ngược lại, tỷ lệ 50/50 có thể xuất hiện do người thử không hiểu gì và chọn ngẫu nhiên.

### 3.2. Đừng ép mọi trạng thái đều có hai đáp án tốt

Sau một quyết định trước đó, một phương án ở bước sau có thể bị đóng. Đó có thể chính là hệ quả cần học. Khi đó, lựa chọn đáng phân tích nằm ở **chuỗi cam kết**, không nhất thiết tại từng màn nút bấm.

Có khác biệt lớn giữa hai trường hợp:

1. Người chơi nhìn được chi phí, chủ động giữ pin và chấp nhận mất thời gian; ở bước sau họ thấy đúng lựa chọn đã bị khóa theo kế hoạch.
2. Người chơi bị buộc chọn ngay, không được biết bước sau cần pin; rồi bị báo thất bại vì một điều kiện chưa từng được truyền đạt.

Trường hợp thứ hai có thể phù hợp nếu game thật sự dạy bằng thử sai và cho phép phục hồi tương xứng. Nhưng không nên mô tả nó là “quyết định có thông tin đầy đủ”. Hãy ghi đúng trải nghiệm định tạo và thử xem người chơi nhận ra quy tắc mới như thế nào.

## 4. Thông tin, khả năng dự đoán và nhịp quyết định

Lựa chọn có ý nghĩa không đòi hỏi biết chắc mọi kết quả. Nó cần đủ cơ sở cho **ý định có thể giải thích**: người chơi đang đặt cược vào giả định gì, chấp nhận rủi ro gì hoặc ưu tiên điều gì.

### 4.1. Tách ba nguồn khó khăn

| Nguồn khó khăn | Cách tạo thử thách | Nguy cơ thiết kế |
| --- | --- | --- |
| Đánh đổi đã biết | Biết giá nhưng phải chọn cái cần giữ | Chi phí không tác động tới phần còn lại của phiên |
| Bất định có tín hiệu | Có dự báo hoặc dấu hiệu, không chắc kết quả | Tín hiệu không nhất quán, người chơi không thể học |
| Thiếu thông tin | Cần tìm hiểu trước khi cam kết | Người chơi bị phạt vì không biết một quy tắc không thể suy ra |

Không dùng xác suất như một cách che thiết kế thiếu khác biệt. Hai nút cùng dẫn tới cùng phân phối kết quả, cùng chi phí và cùng cách thể hiện không tự sâu sắc hơn vì có hoạt ảnh gieo số. Ngược lại, cùng giá trị trung bình nhưng khác mức mất tối đa hoặc khác thời điểm nhận kết quả có thể phục vụ những ưu tiên khác nhau. Khi có ngẫu nhiên, cần xem nhiều kết quả và điều kiện, không phán phương án chỉ từ một lần may hoặc rủi.

### 4.2. Giao diện phải hỗ trợ so sánh

Ở thời điểm cam kết, nên cho người chơi đọc những thông tin cần thiết trong cùng ngữ cảnh:

- Nguồn lực hiện có và đơn vị đo.
- Chi phí chắc chắn của mỗi phương án.
- Điều kiện chưa đạt và lý do bị khóa.
- Hệ quả quan trọng đã biết ở bước sau.
- Dấu hiệu xác nhận lựa chọn và cách xem lại kết quả.

Với điều khiển thời gian thực, không nhất thiết mở bảng thông số giữa hành động. Có thể dùng vị trí, âm thanh, bóng báo hướng, hoạt ảnh chuẩn bị hoặc khoảng cách để truyền thông tin. Nhưng tín hiệu phải có quan hệ ổn định với quy tắc, không chỉ làm đẹp cảnh.

Nếu có hai nút cùng chữ nhưng vị trí khác nhau và người thử liên tục chọn nút trái, hãy đổi thứ tự trong phép thử để xem họ theo nội dung hay theo vị trí. Đây là một cách kiểm tra giả thuyết về giao diện, không phải mẹo ép họ chọn phương án nhà thiết kế mong muốn.

### 4.3. Mật độ lựa chọn cũng là một tham số

Liên tục buộc cân nhắc nhiều bảng có thể làm mất nhịp hành động. Một quyết định khó nên có khoảng đủ để nhận thông tin, cam kết, thấy hệ quả và trở lại vòng chơi. Trong chế độ nhiều người, còn phải xét thời gian người khác chờ, thông tin công khai và quyền quyết định của từng vai trò.

Không gọi một phương án là khả thi chỉ vì nút tồn tại: người chơi phải có đủ cơ hội thao tác trên thiết bị đích, đọc thông tin và thực hiện trước hạn. Độ chính xác của chuột không đại diện cho điều khiển cảm ứng; phản hồi chậm không nên âm thầm làm thay đổi loại quyết định mà game yêu cầu.

```mermaid
flowchart TD
    A["Mục tiêu và trạng thái hiện tại"] --> B["Nhận diện phương án thực sự khả thi"]
    B --> C["Đọc lợi ích, chi phí và điều chưa biết"]
    C --> D["Ưu tiên theo kế hoạch hoặc cách biểu đạt"]
    D --> E["Cam kết một phương án"]
    E --> F["Luật cập nhật trạng thái một lần"]
    F --> G["Phản hồi chi phí và hệ quả"]
    G --> H["So sánh kết quả với dự đoán"]
    H --> A
```

Sơ đồ không buộc người chơi suy nghĩ thành tám bước bằng lời. Nó là bản đồ để nhóm thiết kế tìm chỗ đứt: không đọc được phương án, không hiểu giá, trạng thái cập nhật sai hay không thấy hệ quả.

## 5. Ví dụ hoàn chỉnh: chuyển bộ cảm biến tới trạm

### 5.1. Mục tiêu và dữ kiện

Đây là nguyên mẫu tự xây dựng để học **đánh đổi hai nguồn lực qua hai bước**, không phải thiết kế đã được chơi thử hoặc cân bằng cho sản phẩm thương mại.

Một robot mang bộ cảm biến tới trạm. Phiên bắt đầu với **6 đơn vị pin**, **8 đơn vị thời gian**. Cả hai là đơn vị trừu tượng của mô hình. Không giả định một đơn vị thời gian bằng một giây thực; chưa có chuyển động, vật lý, đồ họa hoặc mạng.

Phiên gồm hai bước theo thứ tự:

| Bước | Mã phương án | Nội dung | Pin mất | Thời gian mất |
| --- | --- | --- | ---: | ---: |
| Chọn đường | `fast` | Đường ngắn | 4 | 2 |
| Chọn đường | `save` | Đường tiết kiệm | 1 | 5 |
| Giao cảm biến | `direct` | Chuyển trực tiếp | 3 | 2 |
| Giao cảm biến | `assist` | Dùng bệ hỗ trợ | 1 | 4 |

Tất cả chi phí được công khai trước bước chọn đường. Không có phần thưởng bí mật hoặc ngẫu nhiên. Một lệnh chọn bị từ chối không làm thay đổi cảm biến hoặc nguồn lực. Phương án hợp lệ trừ chi phí đúng một lần, rồi chuyển bước.

**Điều kiện kết thúc:**

- Hoàn thành bước giao khi hai nguồn lực vẫn không âm: `won`.
- Chưa hoàn thành nhưng không có phương án nào ở bước hiện tại đủ cả pin lẫn thời gian: `lost`.
- Chọn mã không tồn tại, thiếu nguồn lực hoặc gửi hành động sau kết thúc: bị từ chối, không đổi trạng thái.
- Không có hành động chờ hoặc nhận thêm pin. Bản triển khai hoàn chỉnh có thể thêm chúng nhưng phải đánh giá lại toàn bộ không gian lựa chọn.

Được phép dùng hết đúng 0 pin hoặc đúng 0 thời gian ở thời điểm hoàn tất. Với mô hình này, đó là đạt chứ không phải trễ hạn. Nếu game cần giữ mức dự trữ bắt buộc, phải viết một điều kiện khác thay vì sửa ngầm cách so sánh.

### 5.2. Hai đường hoàn tất và ý nghĩa của chúng

| Chuỗi | Tổng pin mất | Tổng thời gian mất | Còn pin | Còn thời gian | Kết quả |
| --- | ---: | ---: | ---: | ---: | --- |
| `fast` → `assist` | 5 | 6 | 1 | 2 | Giao được, dư thời gian nhiều hơn |
| `save` → `direct` | 4 | 7 | 2 | 1 | Giao được, giữ pin nhiều hơn |
| `fast` → `direct` | 7 | 4 | Không thực hiện bước hai | Không đổi do bị từ chối | Thiếu 1 pin trước khi giao |
| `save` → `assist` | 2 | 9 | Không đổi do bị từ chối | Không thực hiện bước hai | Thiếu 1 thời gian trước khi giao |

Hai hàng đầu không trội nhau nếu cùng quan tâm lượng pin và thời gian còn lại. Bản này chưa trao điểm thưởng cho lượng dư. Do đó, nếu người chơi **chỉ quan tâm có giao được hay không**, cả hai chuỗi cùng đạt và phần dự trữ còn lại chỉ là khác biệt tiềm năng. Để biến lựa chọn đó thành một mục tiêu tối ưu cụ thể, phải thêm yêu cầu rõ ràng như “hoàn thành với ít nhất 2 pin còn lại” hoặc “để dành ít nhất 2 thời gian cho nhiệm vụ phụ”. Không nên tuyên bố cảm giác khó chọn đã được chứng minh chỉ bằng bảng số.

Khi ưu tiên thay đổi:

- Yêu cầu giữ ít nhất 2 pin khiến chuỗi `save` → `direct` phù hợp.
- Yêu cầu giữ ít nhất 2 thời gian khiến chuỗi `fast` → `assist` phù hợp.
- Yêu cầu giữ đồng thời ít nhất 2 pin và 2 thời gian không có lời giải trong bốn tổ hợp hiện tại. Đây là lỗi mục tiêu hoặc một tình huống bất khả thi có chủ đích, cần ghi rõ.

### 5.3. Lõi luật JavaScript tự chứa

Lưu đoạn dưới thành `lua-chon.js` rồi chạy bằng `node lua-chon.js` trong môi trường có Node.js. Nó in hai phiên hoàn chỉnh và tự kiểm tra các ca biên; không cài thư viện hay truy cập dịch vụ ngoài. Đây là mô hình luật chạy ở terminal, không phải game có giao diện đồ họa.

```javascript
"use strict";

const steps = Object.freeze([
  Object.freeze({
    id: "route",
    label: "Chọn đường",
    choices: Object.freeze([
      Object.freeze({ id: "fast", label: "Đường ngắn", energy: 4, time: 2 }),
      Object.freeze({ id: "save", label: "Đường tiết kiệm", energy: 1, time: 5 })
    ])
  }),
  Object.freeze({
    id: "delivery",
    label: "Giao cảm biến",
    choices: Object.freeze([
      Object.freeze({ id: "direct", label: "Chuyển trực tiếp", energy: 3, time: 2 }),
      Object.freeze({ id: "assist", label: "Dùng bệ hỗ trợ", energy: 1, time: 4 })
    ])
  })
]);

function freezeState(data) {
  return Object.freeze({
    ...data,
    history: Object.freeze(data.history.map(entry => Object.freeze(entry)))
  });
}

function canPay(state, choice) {
  return state.energy >= choice.energy && state.time >= choice.time;
}

function resolveStatus(state) {
  if (state.step === steps.length) return "won";
  return steps[state.step].choices.some(choice => canPay(state, choice))
    ? "playing"
    : "lost";
}

function newGame(energy = 6, time = 8) {
  if (![energy, time].every(value => Number.isSafeInteger(value) && value >= 0)) {
    throw new RangeError("Pin và thời gian phải là số nguyên an toàn không âm.");
  }
  const data = { step: 0, energy, time, history: [] };
  return freezeState({ ...data, status: resolveStatus(data) });
}

function options(state) {
  if (state.status !== "playing") return [];
  return steps[state.step].choices.map(choice => {
    const missing = [];
    if (state.energy < choice.energy) {
      missing.push(`thiếu ${choice.energy - state.energy} pin`);
    }
    if (state.time < choice.time) {
      missing.push(`thiếu ${choice.time - state.time} thời gian`);
    }
    return {
      ...choice,
      available: missing.length === 0,
      reason: missing.join("; ")
    };
  });
}

function choose(state, choiceId) {
  if (state.status !== "playing") {
    return { accepted: false, state, reason: "Phiên đã kết thúc." };
  }
  const choice = options(state).find(item => item.id === choiceId);
  if (!choice) {
    return { accepted: false, state, reason: "Mã phương án không thuộc bước hiện tại." };
  }
  if (!choice.available) {
    return { accepted: false, state, reason: choice.reason };
  }
  const event = {
    step: steps[state.step].id,
    choice: choice.id,
    spentEnergy: choice.energy,
    spentTime: choice.time,
    remainingEnergy: state.energy - choice.energy,
    remainingTime: state.time - choice.time
  };
  const data = {
    step: state.step + 1,
    energy: event.remainingEnergy,
    time: event.remainingTime,
    history: [...state.history, event]
  };
  const next = freezeState({ ...data, status: resolveStatus(data) });
  return { accepted: true, state: next, reason: "Đã áp dụng lựa chọn." };
}

function assert(condition, label) {
  if (!condition) throw new Error(`FAIL: ${label}`);
}

function runPlan(ids) {
  let state = newGame();
  for (const id of ids) {
    const result = choose(state, id);
    assert(result.accepted, `Kế hoạch phải thực hiện được: ${id}`);
    state = result.state;
  }
  return state;
}

const keepTime = runPlan(["fast", "assist"]);
const keepEnergy = runPlan(["save", "direct"]);
assert(keepTime.status === "won" && keepTime.energy === 1 && keepTime.time === 2,
  "Đường ngắn giữ thời gian");
assert(keepEnergy.status === "won" && keepEnergy.energy === 2 && keepEnergy.time === 1,
  "Đường tiết kiệm giữ pin");

const afterFast = choose(newGame(), "fast").state;
const rejectedDirect = choose(afterFast, "direct");
assert(!rejectedDirect.accepted && rejectedDirect.state === afterFast,
  "Thiếu pin không đổi trạng thái hoặc trừ chi phí");
const afterSave = choose(newGame(), "save").state;
const rejectedAssist = choose(afterSave, "assist");
assert(!rejectedAssist.accepted && rejectedAssist.state === afterSave,
  "Thiếu thời gian không đổi trạng thái");
assert(!choose(afterFast, "fast").accepted, "Không lặp lựa chọn của bước cũ");
assert(!choose(newGame(), "unknown").accepted, "Từ chối mã lạ");
assert(!choose(keepTime, "assist").accepted, "Không áp dụng sau khi kết thúc");
assert(newGame(0, 8).status === "lost", "Không có đường nào đủ pin");
assert(newGame(6, 0).status === "lost", "Không có đường nào đủ thời gian");

const exactStart = newGame(5, 6);
const exactRoute = choose(exactStart, "fast").state;
const exactFinish = choose(exactRoute, "assist").state;
assert(exactFinish.status === "won" && exactFinish.energy === 0 && exactFinish.time === 0,
  "Hoàn tất đúng 0 vẫn đạt");

let rejectedBudget = false;
try { newGame(-1, 8); } catch (error) { rejectedBudget = error instanceof RangeError; }
assert(rejectedBudget, "Không nhận ngân sách âm");
assert(newGame().history.length === 0, "Phiên mới không dùng lại nhật ký cũ");
assert(Object.isFrozen(keepTime) && Object.isFrozen(keepTime.history),
  "Bảo vệ trạng thái và lịch sử khỏi sửa trực tiếp");

console.log("Giữ thời gian:", JSON.stringify(keepTime));
console.log("Giữ pin:", JSON.stringify(keepEnergy));
console.log("PASS: hai kế hoạch và các ca biên.");
```

Hàm `choose` chỉ nhận trạng thái hợp lệ do `newGame` hoặc lần `choose` trước tạo. Bản học tập không có API để nhập trạng thái từ người dùng hoặc mạng. Nếu thêm tải tệp lưu hay máy khách trực tuyến, phải xác thực schema, bước, lịch sử và nguồn thẩm quyền trước khi gọi luật; `Object.freeze` không thay thế việc đó.

### 5.4. Dấu vết nghiệm thu và cách đọc kết quả

Kết quả chính của hai phiên:

```text
Giữ thời gian: step=2, energy=1, time=2, status=won
Giữ pin: step=2, energy=2, time=1, status=won
PASS: hai kế hoạch và các ca biên.
```

Hai dòng đầu thực tế in đối tượng JSON gồm cả lịch sử; bảng dưới rút ra các trường để dễ đối chiếu:

| Lần gọi | Trạng thái trước | Hệ quả luật | Phản hồi cần có nếu làm UI |
| --- | --- | --- | --- |
| `fast` | Bước đường, pin 6, thời gian 8 | Bước giao, pin 2, thời gian 6 | Đã dùng 4 pin, 2 thời gian |
| `direct` | Bước giao, pin 2, thời gian 6 | Bị từ chối, vẫn giữ nguyên | Thiếu 1 pin, chưa giao |
| `assist` | Bước giao, pin 2, thời gian 6 | Thắng, pin 1, thời gian 2 | Đã dùng bệ hỗ trợ; giao thành công |
| `assist` lần nữa | Đã thắng | Bị từ chối, không trừ thêm | Phiên đã kết thúc |

Không đưa hành động bị từ chối vào `history` như một chi phí đã phát sinh. Nếu muốn đo các lần người chơi thử nút bị khóa, ghi chúng vào dữ liệu quan sát riêng với `accepted=false`; không làm sai lịch sử nghiệp vụ của phiên.

### 5.5. Vì sao chọn cấu trúc này?

1. **Hai nguồn lực có chỗ sử dụng rõ:** pin và thời gian cùng ràng buộc bước giao; không chỉ là hai bộ đếm trang trí.
2. **Cam kết trước đổi khả năng sau:** `fast` làm `direct` không đủ pin; `save` làm `assist` không đủ thời gian. Người chơi có thể dự đoán vì toàn bộ giá được công khai.
3. **Hai chuỗi đạt giữ hai loại dự trữ khác nhau:** không gán một trọng số điểm bí mật để tuyên bố một chuỗi luôn hay hơn.
4. **Luật và phản hồi tách biệt:** chi phí được xác nhận trong `choose`; UI chỉ trình bày kết quả. Thay âm thanh hoặc thời lượng animation không làm đổi giá.
5. **Đầu vào không hợp lệ không trở thành hình phạt ngầm:** người chơi bấm nhầm mã không bị mất pin; hành động sau kết thúc không thể tạo giao hàng lần hai.

**Giới hạn đáng chú ý:** bản này kiểm chứng tính nhất quán của một đánh đổi, chưa chứng minh độ hấp dẫn. Hai bước quá nhỏ để tạo chiến thuật dài hạn; sau khi đã biết hai chuỗi, người chơi có thể không cần cân nhắc lại. Muốn mở rộng, nên thay đổi bối cảnh có mục tiêu như ưu tiên dự trữ, chi phí từng chặng hoặc thông tin nhận được, rồi kiểm tra lại tính khả thi. Đừng thêm ngẫu nhiên hoặc nhiều lựa chọn chỉ để làm bảng lớn hơn.

## 6. Chơi thử để biết người chơi đang chọn vì điều gì

Một phép thử nhỏ nên có câu hỏi cụ thể: **người chơi có lập kế hoạch theo nguồn lực hay chỉ chọn theo tên đường?** Không cần đo mọi thứ ngay.

Một kịch bản cho nguyên mẫu trên:

1. Cho xem ngân sách, mục tiêu giao hàng và bảng chi phí của cả hai bước.
2. Trước lần chọn đầu, hỏi người thử dự đoán sẽ còn nguồn lực nào và dùng cách giao nào. Ghi dự đoán như lời của họ, không sửa câu trả lời.
3. Để họ thực hiện, ghi lựa chọn được chấp nhận, lựa chọn bị từ chối và trạng thái thực tế.
4. Sau phiên, hỏi phần nào khác với dự đoán và họ thấy hệ quả ở đâu.
5. Cho một mục tiêu khác: giữ ít nhất 2 pin thay vì ít nhất 2 thời gian; xem họ có thay đổi kế hoạch theo lý do phù hợp không.

Việc hỏi trước có thể làm người thử chú ý hơn bình thường. Nếu cần quan sát hành vi tự nhiên, dùng một lượt khác không hỏi trước và ghi rõ khác biệt kịch bản; không gộp kết quả như cùng một điều kiện.

| Quan sát | Có thể gợi ý | Chưa được kết luận |
| --- | --- | --- |
| Người thử giải thích đúng chuỗi nhưng bấm sai nút | Vấn đề vị trí, nhãn hoặc thao tác | Họ không hiểu đánh đổi |
| Người thử liên tục chọn `fast` vì nghĩ “nhanh” luôn thắng | Nhãn hoặc mục tiêu tạo thiên lệch; chưa nhìn được pin | Cần tăng giá đường ngắn ngay |
| Người thử biết hai chuỗi nhưng nói không quan tâm lượng dư | Lượng dư không gắn mục tiêu hiện tại | Mọi lựa chọn của game đều vô nghĩa |
| Người thử đổi chuỗi khi yêu cầu dự trữ đổi | Có dấu hiệu ra quyết định theo bối cảnh | Game đã cân bằng hoặc hợp mọi người |
| Tỷ lệ chọn hai đường bằng nhau | Có phân bố hành vi trong nhóm thử | Cả hai đường được hiểu và có giá trị ngang nhau |

Trong game nhiều người, còn phải ghi ai có thông tin nào và ai có quyền quyết định. Một lựa chọn tốt cho đội có thể kém cho mục tiêu cá nhân; không được tính “trội” bằng cách âm thầm dùng mục tiêu của người thiết kế thay cho mục tiêu đã công bố cho người chơi.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Hệ quả | Hướng sửa cụ thể |
| --- | --- | --- |
| Hai phương án khác tên nhưng cùng chi phí, kết quả và phản hồi liên quan | Người chơi không có lý do phân biệt, trừ khi có ý nghĩa biểu đạt riêng | Bỏ lựa chọn thừa hoặc bổ sung khác biệt thật, rồi truyền đạt đúng khác biệt ấy |
| Một phương án rẻ hơn, nhanh hơn, nhận nhiều hơn trong mọi bối cảnh xét | Quyết định thành việc tìm nút đúng một lần | Kiểm tra toàn chuỗi; tạo bối cảnh có ưu tiên khác hoặc chủ đích dùng nó làm hướng dẫn, không gọi là đánh đổi |
| Chi phí được trừ ở cuối animation | Bỏ qua animation có thể làm lệch luật; bấm lại có thể trừ nhiều lần | Cam kết chi phí một lần ở lõi luật, phát sự kiện để phần trình bày phản hồi |
| Che điều kiện quan trọng nhưng vẫn mô tả là lựa chọn có thông tin | Người chơi không thể lập kế hoạch như yêu cầu | Công khai loại hệ quả hoặc thiết kế nhịp học/thử lại tương xứng với điều chưa biết |
| Nhìn một người chọn A nhiều rồi giảm sức mạnh A | Có thể phạt phong cách chơi hoặc sửa nhầm lỗi UI | Kiểm tra trạng thái, mục tiêu, lý do chọn và khả năng đọc B trước khi chỉnh số |
| Mọi quyết định đều không đảo được và mất mát lớn | Người chơi tránh thử, nhịp chơi chậm vì sợ sai | Chọn mức cam kết phù hợp vai trò của quyết định; cho thử, xem trước hoặc phục hồi ở nơi cần học |

Không phải mọi lỗi đều sửa bằng thay số. Nếu người chơi không biết pin dùng làm gì, tăng hoặc giảm pin có thể làm vấn đề khó nhận ra hơn. Trước hết xác định lỗi ở luật, thông tin, mục tiêu hay thao tác.

## Bài thực hành

### Bài 1. Tìm phương án trội và kiểm tra giả định

Một màn chỉ có một lần vượt sông. Người chơi muốn tới cùng bờ đích, giữ càng nhiều thời gian và pin càng tốt; không có vật phẩm, thông tin, cảnh thưởng hoặc hệ quả khác.

- Cầu A mất 2 thời gian và 1 pin.
- Phà B mất 4 thời gian và 2 pin.
- Cầu dây C mất 1 thời gian và 4 pin.

Hãy xác định cặp có quan hệ trội, cặp có đánh đổi và một thay đổi thiết kế có thể làm B có vai trò mà không chỉ đổi tên. Với thay đổi đề xuất, nêu điều cần công khai để người chơi có cơ sở chọn.

### Bài 2. Đổi ngân sách của nguyên mẫu

Giữ nguyên hai bước, bốn phương án của ví dụ. Thay ngân sách đầu thành **5 pin, 7 thời gian**. Liệt kê bốn tổ hợp, tổng chi phí và tính khả thi. Nếu mục tiêu phụ là giữ ít nhất 1 pin khi giao, có tổ hợp nào đạt không? Giải thích mà không bỏ qua điều kiện thời gian.

### Bài 3. Phân biệt có hệ quả với người chơi hiểu hệ quả

Trong một lượt chơi thử giả định có sáu người, cả sáu thấy bảng chi phí nhưng bốn người nói sau phiên rằng họ tưởng “dùng bệ hỗ trợ” được hoàn pin. Nhật ký cho thấy luật trừ pin đúng. Cả bốn đã chọn `fast`; hai người còn lại cũng chọn `fast` vì muốn giữ thời gian.

Viết kết luận trong hai câu, nêu một thay đổi thông tin và một phép thử tiếp theo để kiểm tra giả thuyết. Không được kết luận “sáu người đều thích đường nhanh” hoặc “cần giảm sức mạnh đường nhanh”.

### Bài 4. Thiết kế quyết định theo mục tiêu dự trữ

Một nguyên mẫu một chặng bắt đầu với **8 pin và 9 thời gian**. Ba đường đều tới cùng trạm và không có rủi ro, phần thưởng hay hệ quả khác:

| Đường | Pin mất | Thời gian mất |
| --- | ---: | ---: |
| A | 6 | 3 |
| B | 4 | 5 |
| C | 2 | 7 |

Mục tiêu hiện tại yêu cầu tới trạm với **ít nhất 4 pin và ít nhất 3 thời gian còn lại**. Chi phí được cam kết một lần khi xác nhận; đủ đúng ngưỡng vẫn đạt. Hành động có mã lạ, không trả đủ chi phí hoặc đến sau kết thúc bị từ chối và không đổi trạng thái. Một đường trả được chi phí nhưng không đạt dự trữ vẫn được chọn, song giao diện phải cảnh báo trước khi xác nhận và phiên chốt không đạt mục tiêu.

Hãy nộp: (a) bảng nguồn lực còn lại, khả năng trả giá và kết quả của ba đường; (b) kết luận về quan hệ trội theo hai nguồn lực cuối; (c) nội dung xem trước trước khi xác nhận đường A và một ca kiểm tra đúng ngưỡng của đường B; (d) hai bộ mục tiêu dự trữ khác nhau, trong đó một bộ chỉ A đạt và bộ kia chỉ C đạt, để kiểm tra người chơi có đổi kế hoạch theo bối cảnh. Không thay chi phí để ép tỷ lệ chọn 50/50. Nêu rõ vì sao mục tiêu hiện tại có thể chỉ có một lời giải dù cả ba đường đều không trội nhau về lượng dư.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** A trội B theo đúng hai tiêu chí đã nêu: A dùng ít hơn cả thời gian và pin. A và C có đánh đổi vì C nhanh hơn nhưng tốn pin hơn; B và C cũng có đánh đổi riêng, nhưng B vẫn không cần thiết nếu A cùng khả dụng. Có thể cho B đi qua điểm quan sát mở thông tin về chặng sau, hoặc tới một khu vực phục vụ mục tiêu khác. Khi thêm điều đó, màn không còn đúng giả định “không có hệ quả khác”, vì vậy phải cập nhật đặc tả, cách hiển thị lợi ích và phép thử. Đặt tên “phà đẹp” mà không có giá trị trải nghiệm hoặc hệ quả được nhận biết không tự tạo một chiến thuật mới.

**Bài 2.** `fast` → `direct` cần 7 pin, 4 thời gian: không đủ pin. `fast` → `assist` cần 5 pin, 6 thời gian: đạt, còn 0 pin và 1 thời gian. `save` → `direct` cần 4 pin, 7 thời gian: đạt, còn 1 pin và 0 thời gian. `save` → `assist` cần 2 pin, 9 thời gian: không đủ thời gian. Mục tiêu phụ giữ ít nhất 1 pin chỉ đạt bằng `save` → `direct`; dùng hết đúng 0 thời gian vẫn được phép theo luật mẫu. Không chọn chuỗi cuối chỉ vì nó giữ nhiều pin: nó không hoàn tất trong hạn.

**Bài 3.** Luật có hệ quả nhất quán nhưng lời giải thích của bốn người cho thấy cách hiểu chi phí bệ hỗ trợ cần được kiểm tra; chưa có bằng chứng rằng cả sáu chọn đường nhanh vì cùng lý do. Có thể đổi nhãn mô tả thành “Tốn 1 pin, 4 thời gian” và giữ biểu tượng chi phí cạnh nút; chạy lượt mới với cùng ngân sách, ghi dự đoán nguồn lực sau chọn trước khi thao tác và đối chiếu lời giải thích sau phiên. Lượt mới chỉ cung cấp thêm bằng chứng trong nhóm và điều kiện đó, không tự chứng minh vấn đề đã hết trên mọi thiết bị.

**Bài 4.** Sau khi trả giá:

| Đường | Còn pin | Còn thời gian | Trả đủ giá? | Giữ ít nhất 4 pin và 3 thời gian? |
| --- | ---: | ---: | --- | --- |
| A | 2 | 6 | Có | Không, thiếu 2 pin so với mục tiêu |
| B | 4 | 4 | Có | Có |
| C | 6 | 2 | Có | Không, thiếu 1 thời gian so với mục tiêu |

Không đường nào trội đường nào khi cùng tối đa hóa hai nguồn lực còn lại: thêm pin luôn phải đổi bằng bớt thời gian. Tuy nhiên, **không bị trội không đồng nghĩa với đạt mọi mục tiêu**; ngưỡng nhiệm vụ hiện tại chỉ chấp nhận B.

Xem trước A có thể ghi: “Tốn 6 pin và 3 thời gian. Sau chọn còn 2 pin, 6 thời gian; nhiệm vụ cần ít nhất 4 pin. Chọn đường này sẽ kết thúc mà không đạt mục tiêu.” Khi xác nhận, lõi luật trừ đúng một lần rồi chốt kết quả không đạt; cảnh báo không được tự sửa ngân sách hoặc cam kết thay người chơi. Nếu hủy xác nhận, nguồn lực vẫn 8 và 9.

Ca kiểm tra B: **Given** phiên đang chơi, nguồn lực 8/9 và yêu cầu dự trữ 4/3; **When** xác nhận B; **Then** còn 4/4, kết thúc đạt, pin bằng đúng ngưỡng vẫn được chấp nhận. Gửi lại B sau kết thúc phải bị từ chối, giữ 4/4 và không thêm một lần chi phí.

Hai mục tiêu thay thế hợp lệ là **giữ ít nhất 2 pin và 5 thời gian** (chỉ A đạt) và **giữ ít nhất 5 pin và 2 thời gian** (chỉ C đạt). Công khai mục tiêu trước khi chọn, giữ nguyên bảng giá, rồi ghi dự đoán, lựa chọn và lý do của người thử. Sự thay đổi lựa chọn có lý do theo mục tiêu là bằng chứng phù hợp hơn tỷ lệ chia đều; nó vẫn chưa tự chứng minh cả trải nghiệm dài hạn đã thú vị. Nếu nhiệm vụ luôn giữ một bộ ngưỡng cố định và không có hệ quả khác, đây chủ yếu là bài lập kế hoạch tìm đường đạt, không nên quảng bá như một đánh đổi mở còn cân bằng mãi sau khi đã học đáp án.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai cách trang trí cùng chỉ số vẫn có thể là lựa chọn có ý nghĩa?
2. Vì sao hai đường không trội về chi phí tức thời vẫn có thể không tạo đánh đổi đáng kể trong toàn phiên?
3. Trong ví dụ, bị từ chối `direct` sau khi chọn `fast` có phải lúc nào cũng là lỗi thiết kế không?
4. Vì sao tỷ lệ chọn 50/50 không chứng minh hai phương án đã cân bằng?
5. Một bảng giá chính xác nhưng chỉ xuất hiện rất ngắn trên màn hình cảm ứng đã bảo đảm người chơi được chọn có thông tin chưa?
6. Vì sao cần tách việc ghi nhận một lần bấm bị từ chối khỏi nhật ký chi phí đã cam kết?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Giá trị có thể nằm ở biểu đạt, thẩm mỹ hoặc nhận diện chứ không chỉ ở sức mạnh. Cần kiểm tra người chơi có nhận ra và muốn sử dụng khác biệt đó không.
2. Một tài nguyên có thể không bao giờ được dùng tiếp, hoặc mọi đường đều quy về cùng hệ quả có liên quan. Phải theo chuỗi sử dụng và mục tiêu, không chỉ nhìn hai cột giá ban đầu.
3. Không. Đó có thể là hệ quả cam kết trước đã được công khai và được người chơi chủ động chấp nhận. Nếu thiếu thông tin hoặc tín hiệu làm họ hiểu sai, mới cần điều tra trải nghiệm bị ép hay bị đánh lừa ngoài chủ đích.
4. Chọn ngẫu nhiên vì không hiểu, bấm theo vị trí hoặc hai nhóm có mục tiêu khác nhau đều có thể tạo cùng tỷ lệ. Cần phân tích lý do, trạng thái, kết quả và cơ hội thực hiện từng phương án.
5. Chưa. Thông tin đúng phải còn đọc và sử dụng được trong điều kiện thao tác thực tế; hạn quá ngắn, nhãn bị che hoặc mục tiêu chạm nhỏ có thể làm mất cơ hội so sánh. Cần thử trên thiết bị đích, quan sát xem người chơi đọc được hệ quả trước lúc cam kết hay không.
6. Lần bấm bị từ chối là dữ kiện quan sát hành vi, không phải giao dịch làm đổi nguồn lực. Gộp chúng có thể khiến báo cáo tính chi phí hai lần hoặc mô tả sai nguyên nhân thất bại; nên lưu dấu vết quan sát với trạng thái từ chối và giữ nguyên nguồn lực, còn nhật ký luật chỉ ghi quyết định đã áp dụng.

</details>

## Checklist nghiệm thu lựa chọn và đánh đổi

- [ ] Ghi rõ mục tiêu, trạng thái và tiêu chí dùng để so sánh các phương án.
- [ ] Phân biệt phương án chưa đủ điều kiện, bị trội và không hợp ưu tiên của người chơi.
- [ ] Chỉ ra ít nhất một hệ quả liên quan hoặc giá trị biểu đạt có thể nhận biết của từng lựa chọn được giữ.
- [ ] Đối chiếu chi phí cả chuỗi, gồm nguồn lực bị khóa và cơ hội bị bỏ lỡ ở bước sau.
- [ ] Công khai chi phí, điều kiện và mức cam kết cần biết trước khi xác nhận, trong điều kiện đọc được trên thiết bị đích.
- [ ] Chốt chi phí trong lõi luật đúng một lần; hiệu ứng hoặc callback giao diện không cấp hay trừ thêm nguồn lực.
- [ ] Kiểm tra thiếu pin, thiếu thời gian, đủ đúng ngưỡng và mục tiêu bất khả thi bằng kết quả cụ thể.
- [ ] Từ chối mã lạ, phương án của bước cũ và hành động sau kết thúc mà không đổi trạng thái hoặc lịch sử chi phí.
- [ ] Đối chiếu kết quả hiển thị với nguồn lực và nhật ký luật sau từng lựa chọn được chấp nhận.
- [ ] Kiểm tra lý do chọn và cách hiểu hệ quả, không dùng riêng tỷ lệ chọn để kết luận cân bằng hay độ hấp dẫn.
- [ ] Ghi riêng dữ kiện giả định, dấu vết kiểm thử mã và quan sát người chơi; không trình bày kế hoạch chơi thử như kết quả đã có.

## Ghi nhớ

**Khác biệt phải có thật, điều quan trọng phải đọc được, cam kết phải được thực thi và hệ quả phải nối lại được với quyết định**. Một bảng có nhiều phương án là đầu vào cho thiết kế; bằng chứng về lựa chọn có ý nghĩa chỉ xuất hiện khi đặt bảng đó vào mục tiêu và trải nghiệm thực tế của người chơi.

## Tài liệu tham khảo

- [Sid Meier — Interesting Decisions, GDC 2012](https://www.gdcvault.com/play/1015756/Do-Say-The-Right-Thing): nguồn bài trình bày của nhà thiết kế về các loại quyết định, nhịp lựa chọn, thông tin và phản hồi. Dùng để mở rộng góc nhìn thiết kế; các số liệu và luật robot trong bài này là ví dụ tự xây dựng.
- [Matthias Worch — Decisions That Matter: Meaningful Choice in Game and Level Design](https://www.worch.com/2014/03/23/decisions-that-matter/): trang bài giảng của tác giả, dẫn tới tài liệu về lựa chọn, không gian khả năng và quyền tác động ở cấp thiết kế màn chơi.
- [Robin Hunicke, Marc LeBlanc và Robert Zubek — MDA: A Formal Approach to Game Design and Game Research](https://aaai.org/papers/ws04-04-001-mda-a-formal-approach-to-game-design-and-game-research/): nguồn nghiên cứu gốc cho việc nối cơ chế, hành vi phát sinh và trải nghiệm; dùng để tránh suy từ bảng luật rằng cảm giác mong muốn chắc chắn đã xuất hiện.
