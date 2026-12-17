# Kết hợp kỹ năng, chiến thuật, may rủi và thông tin

> **Trọng tâm bài học:** một kết quả trong game có thể đồng thời đến từ cách người chơi thực hiện thao tác, phương án họ chọn, tình huống hệ thống tạo ra và thông tin họ được thấy. **Nguyên tắc cốt lõi:** chỉ rõ mỗi yếu tố tác động vào quyết định nào và ghi nhận nguồn hệ quả riêng, thay vì thêm một phép tung số rồi gọi toàn bộ kết quả là may rủi.

## Mục tiêu học tập

- Phân biệt kỹ năng thực hiện, quyết định chiến thuật, yếu tố ngẫu nhiên và bất định do thiếu thông tin trong một vòng chơi.
- Xác định thời điểm xuất hiện của biến ngẫu nhiên và cửa sổ phản ứng dành cho người chơi.
- Viết luật mua hoặc làm lộ thông tin có chi phí, phạm vi và giới hạn rõ ràng.
- Phân tích một phương án bằng cả kết quả trung bình, rủi ro mất phiên và tài nguyên còn lại.
- Xây lõi nguyên mẫu có dữ liệu ngẫu nhiên được kiểm soát để kiểm chứng quan hệ giữa hành động và kết quả.

## 1. Bốn góc nhìn vào cùng một tình huống

Giả sử nhân vật phải vượt một cây cầu có gió. Người chơi chọn đi thẳng hoặc vòng xa, có thể dùng pin để quét gió và cần bấm đúng nhịp khi đi thẳng. Một lần qua cầu không nên được giải thích bằng một nhãn duy nhất.

| Yếu tố | Câu hỏi cần đặt | Ví dụ trên cây cầu | Điều không thể suy ra ngay |
| :--- | :--- | :--- | :--- |
| Kỹ năng thực hiện | Người chơi làm tốt hành động đã chọn tới mức nào? | Bấm gần nhịp chuẩn, điều chỉnh hướng kịp lúc | Người thắng một lần chưa chắc có kỹ năng tốt hơn |
| Chiến thuật | Người chơi chọn phương án nào trước tình huống hiện tại? | Đi vòng khi gần hết máu, giữ đường thẳng khi sắp hết giờ | Một lựa chọn hợp lý không bảo đảm thắng trong mọi kết quả |
| May rủi | Biến nào do cơ chế ngẫu nhiên quyết định thay vì hành động hiện tại? | Lượt gió có giật hay không | Có ngẫu nhiên không đồng nghĩa với người chơi không còn ảnh hưởng |
| Thông tin | Người chơi biết, có thể suy ra hoặc chưa biết điều gì lúc chọn? | Biết xác suất theo thời tiết, chưa biết lượt gió cụ thể | Không biết kết quả không chứng minh kết quả được sinh ngẫu nhiên |

Các nhóm này không phải bốn ô loại trừ nhau. Nhận diện quy luật và chọn chiến thuật cũng là kỹ năng nhận thức. Bài học tách **kỹ năng thực hiện** khỏi **chất lượng lựa chọn** để dễ tìm nguyên nhân khi chơi thử: người chơi chọn đúng nhưng bấm trượt khác với người bấm chuẩn vào phương án không phù hợp.

Một game theo lượt vẫn có kỹ năng: đọc trạng thái, dự báo và quản lý nguồn lực. Một game hành động nhanh vẫn có chiến thuật: chọn vị trí, thời điểm và mức rủi ro. Không lấy tốc độ thao tác làm định nghĩa duy nhất của năng lực người chơi.

### 1.1. Chiến thuật và chiến lược là phạm vi quyết định

Trong bài này, **chiến thuật** là điều chỉnh phương án trong một tình huống hoặc một đoạn chơi ngắn; **chiến lược** là định hướng phân bổ nguồn lực và mục tiêu qua nhiều tình huống. Ranh giới tùy game, không phải một số giây cố định.

- Chiến lược: giữ ít nhất một lượt quét cho đoạn có tín hiệu thời tiết nguy hiểm.
- Chiến thuật: ở đoạn hiện tại, đã biết có gió giật và còn đủ thời gian nên đi vòng.
- Thực hiện: bấm tại nhịp chuẩn khi đã quyết định đi thẳng.
- Kết quả ngẫu nhiên: gió giật xuất hiện theo luật của đoạn, không phải do người chơi bấm kém.

Tài liệu thiết kế nên ghi rõ quan hệ này. Nếu người chơi không có cơ hội đọc tín hiệu trước khi hành động được chốt, không thể kỳ vọng họ dùng tín hiệu đó để chọn chiến thuật ở chính lần ấy.

## 2. Xác định phần người chơi kiểm soát được

Một hành động cần có hợp đồng đầu vào và hệ quả. Với thao tác căn nhịp, ít nhất phải chốt:

1. Nhịp chuẩn được xác định theo đồng hồ nào.
2. Người chơi nhận tín hiệu trước bao lâu và bằng những kênh nào.
3. Cửa sổ thành công rộng bao nhiêu, có tính cả hai biên không.
4. Khi không có đầu vào thì tính là bỏ lượt, trượt nhịp hay giữ nguyên trạng thái.
5. Đầu vào ở trạng thái đã kết thúc được xử lý thế nào.

Ví dụ nguyên mẫu quy định sai lệch `offsetSeconds` so với nhịp chuẩn. Nếu `abs(offsetSeconds) <= 0.08`, thao tác được coi là trúng nhịp. Mốc 0,08 giây là số tự đặt để luyện thiết kế, không phải khuyến nghị chung cho mọi thiết bị hoặc nhóm người chơi.

**Điều chỉnh cửa sổ thành công thay đổi yêu cầu thực hiện, không tự sửa một quyết định chiến thuật kém.** Nếu đường thẳng chắc chắn làm hết máu do gió, bấm chuẩn chỉ giúp tránh phần thiệt hại do trượt nhịp; nó không xóa phần thiệt hại môi trường mà luật đã công bố.

### 2.1. Phân biệt kỹ năng với độ khó do thiết bị

Lệch nhịp quan sát được có thể chịu ảnh hưởng của độ trễ input, thời điểm hiển thị, tốc độ khung hình và cách đo. Vì thế, một bộ số liệu bấm trượt không đủ chứng minh người chơi thiếu khả năng.

Với nguyên mẫu chơi thật, cần kiểm tra trên thiết bị đích, giữ cách đo nhất quán và cho phép hiệu chỉnh nếu trải nghiệm đòi hỏi. Trong phần mã phía dưới, sai lệch được truyền vào như dữ liệu kiểm thử. Nó giúp kiểm chứng luật, **không phải phép đo năng lực vận động của con người** và chưa kiểm thử được cảm giác điều khiển.

Các lựa chọn hỗ trợ có thể gồm tín hiệu âm thanh kết hợp hình ảnh, chế độ luyện không mất phiên hoặc cửa sổ nhịp rộng hơn. Nếu có bảng xếp hạng dùng để so sánh, phải xác định quy tắc phân nhóm và ghi nhận cấu hình; không lặng lẽ thay điều kiện rồi coi mọi kết quả có cùng ý nghĩa.

### 2.2. Tăng kỹ năng phải tạo ra cải thiện đọc được

Một câu hỏi hữu ích: giữ cùng tình huống và cùng lựa chọn, thực hiện tốt hơn có làm kết quả tốt hơn không? Nếu không, nguyên nhân có thể là:

- Phần thưởng kỹ năng quá nhỏ so với biến thiên do môi trường.
- Hệ thống đã chốt kết quả trước, hoạt ảnh input chỉ mang tính trang trí.
- Phản hồi không tách được phần thiệt hại do trượt thao tác với phần do hoàn cảnh.
- Cửa sổ chấp nhận không khớp tín hiệu mà người chơi nhìn hoặc nghe.

Không nhất thiết loại bỏ may rủi. Điều cần làm là để người chơi nhận ra mình đã cải thiện ở đâu và vì sao kết quả cuối vẫn có thể khác.

## 3. Đặt may rủi ở đúng thời điểm

### 3.1. Ngẫu nhiên trước lựa chọn và sau cam kết

Hai cách đặt ngẫu nhiên tạo cơ hội phản ứng khác nhau:

| Cách đặt | Ví dụ | Cơ hội cho người chơi | Ràng buộc cần ghi |
| :--- | :--- | :--- | :--- |
| Tạo tình huống trước khi chọn | Sinh bố trí vật cản, rồi cho người chơi quan sát | Điều chỉnh đường đi theo tình huống mới | Phải có đủ tín hiệu và thời gian để đọc tình huống |
| Giải quyết kết quả sau khi chọn | Chốt hành động, rồi xét một biến cố ngẫu nhiên | Quản lý rủi ro trước khi cam kết; phản ứng ở lượt sau nếu còn | Công bố đúng miền kết quả, chi phí và mức tổn thất có thể xảy ra |
| Kết quả đã tạo nhưng còn ẩn | Gió của đoạn đã được sinh, người chơi chỉ biết dự báo | Mua thông tin hoặc chọn phương án bền vững | Việc quan sát không được vô tình sinh lại kết quả |

Các mô tả trên là công cụ phân tích, không phải bảng xếp hạng cách nào luôn tốt hơn. Một kết quả ngẫu nhiên sau cam kết có thể tạo hồi hộp, nhưng mức phạt và cơ hội phục hồi phải phù hợp mục tiêu trải nghiệm. Tình huống sinh trước cũng có thể gây bất lực nếu không có lựa chọn khả thi nào sau khi nhìn thấy nó.

### 3.2. Xác suất không phải lời hứa cho từng chuỗi ngắn

Nếu một biến cố độc lập có xác suất 25% ở mỗi lần thử theo mô hình, không có quy tắc nào buộc nó xảy ra đúng một lần trong bốn lượt. Sau vài lần không xuất hiện, lần kế tiếp không tự tăng xác suất nếu hệ thống không có cơ chế bù được thiết kế riêng.

Một chuỗi 100 lượt có thể có ít hoặc nhiều hơn 25 biến cố. Kiểm tra tỷ lệ bằng nhiều mẫu chỉ là một phần; còn cần kiểm tra điểm biên, thứ tự xử lý và việc lấy mẫu có đúng luật hay không.

Nếu nhóm muốn tránh chuỗi bất lợi quá dài, có thể chọn luật khác, chẳng hạn túi vật phẩm được xáo rồi rút không hoàn lại hoặc xác suất tăng theo bộ đếm. Khi ấy các lượt không còn có cùng mô hình độc lập ban đầu. Phải mô tả đúng luật thật; đừng vẫn hiển thị một con số như thể mọi lần rút có cùng xác suất không điều kiện.

### 3.3. Công bằng cần được định nghĩa theo mục tiêu

Hai người dùng cùng phân phối ngẫu nhiên là một loại đối xứng, nhưng không bảo đảm họ gặp tình huống giống nhau trong một phiên ngắn. Hai người dùng cùng bản đồ và cùng chuỗi biến cố thuận tiện cho so sánh, nhưng nếu một người biết trước chuỗi còn người kia không biết thì thông tin lại bất đối xứng.

Trước khi gọi luật là công bằng, cần hỏi:

- Đang so sánh cơ hội trước phiên, điều kiện của cùng một thử thách hay kết quả cuối?
- Có lợi thế từ thiết bị, vai trò, lịch sử chơi hoặc thông tin được tiết lộ không?
- Kết quả xấu có được truyền đạt trước như một khả năng hợp lệ không?
- Người chơi có phương án giảm rủi ro hoặc phục hồi phù hợp với loại game không?

Đối với game cạnh tranh, thiết kế còn phải xác định nguồn trạng thái có thẩm quyền. Một nguyên mẫu cục bộ cho phép chạy lại cùng dữ kiện chưa giải quyết đồng bộ mạng, chống gian lận hoặc giữ bí mật trước một máy khách có thể bị kiểm soát.

## 4. Thông tin làm thay đổi chất lượng quyết định

### 4.1. Tách trạng thái thật và điều người chơi được thấy

Có thể chia dữ liệu thành ba lớp thực hành:

- **Công khai:** thời gian còn lại, máu hiện tại, luật xử lý thiệt hại.
- **Có điều kiện quan sát:** trạng thái gió chỉ hiện sau khi quét bằng pin.
- **Chưa biết nhưng có mô hình:** chưa quét nên chỉ biết khả năng có gió theo dự báo.

Bất định cũng có thể đến từ thông tin về người chơi khác hoặc từ một quy luật chưa học được, không chỉ từ bộ sinh số. Đừng dùng cùng một biểu tượng “?” cho mọi loại thiếu hiểu biết nếu người chơi cần hành động khác nhau để giải quyết chúng.

Trong mã, không đưa trực tiếp trạng thái bí mật vào dữ liệu giao diện rồi chỉ ẩn bằng CSS. Tách một hàm quan sát chỉ trả những gì người chơi được quyền thấy. Cách tách này giúp kiểm thử hợp đồng thông tin; với nhiều người qua mạng, ranh giới bảo mật còn phải nằm ở máy chủ hoặc thành phần có thẩm quyền thích hợp.

### 4.2. Giá trị của thông tin phụ thuộc quyết định sau đó

Một lượt quét không tự có ích chỉ vì nó tiết lộ điều mới. Nó có giá trị hành động khi có khả năng làm thay đổi lựa chọn hoặc cách thực hiện.

Ví dụ còn 1 máu và còn đủ thời gian cho đường vòng: biết chắc có gió giúp tránh đường thẳng gây mất máu. Ngược lại, nếu mọi phương án đã bị chốt và thông tin không thể thay đổi điều gì, quét ngay lúc ấy có thể chỉ giúp giải thích kết quả, không giảm rủi ro của hành động đã thực hiện.

Thông tin có thể tốn pin, thời gian, cơ hội hoặc yêu cầu đến đúng vị trí. Cần quyết định:

1. Chi phí trừ khi yêu cầu quét được chấp nhận hay khi hoạt ảnh kết thúc?
2. Kết quả quét áp dụng cho đoạn hiện tại hay cả màn?
3. Quét lại có lấy kết quả mới không?
4. Thông tin cũ được đánh dấu hết hiệu lực khi chuyển đoạn ra sao?

Một lỗi đặc biệt dễ gây khai thác là **mỗi lần mở bảng thông tin lại sinh kết quả mới**. Khi người chơi có thể mở đi mở lại miễn phí, việc “quan sát” đã biến thành công cụ chọn lại kết quả.

### 4.3. Tín hiệu phải tương ứng với quy tắc

Nếu giao diện ghi “gió mạnh: 75%”, còn mã dùng ngưỡng 0,25 thì vấn đề không phải người chơi chưa hiểu xác suất. Đó là sai hợp đồng giữa trình bày và luật.

Nếu chỉ dùng từ “nguy hiểm” thay vì con số, vẫn cần xác định nhóm muốn người chơi học điều gì và học qua bao nhiêu lượt. Có thể chủ đích để một phần luật ẩn, nhưng không được dùng sự mơ hồ để che lỗi hoặc để đổi quy tắc sau khi người chơi cam kết.

## 5. So sánh phương án bằng nhiều đại lượng

Giả sử đường thẳng gây:

- 1 sát thương nếu có gió giật, xác suất `p`.
- Thêm 1 sát thương nếu trượt nhịp, với xác suất trúng nhịp của một nhóm thử được mô hình hóa là `q`.

Theo mô hình này, sát thương kỳ vọng là:

```text
E[sát thương] = p + (1 - q)
```

Do cộng hai biến chỉ báo, công thức kỳ vọng trên không cần giả định hai biến độc lập. Tuy nhiên, nếu muốn nhân để tính xác suất **cùng có gió và trượt nhịp**, phải có thêm giả định độc lập hoặc mô hình phụ thuộc thích hợp.

Ví dụ `p = 0,25`, `q = 0,8` cho kỳ vọng `0,45` sát thương mỗi lượt trong mô hình. Đây không phải kết quả thực nghiệm. Nếu giả định độc lập, xác suất nhận đủ 2 sát thương là `0,25 × 0,2 = 0,05`. Với `p = 0,75`, cùng `q`, hai con số tương ứng là `0,95` và `0,15`.

Một người còn 1 máu có thể không chọn phương án có kỳ vọng tốt nhất, vì chỉ một sát thương đã kết thúc phiên. Một người sắp hết giờ có thể không thể trả chi phí cho phương án an toàn. **Kỳ vọng không thay thế phân tích ngưỡng sống sót, hạn thời gian và hậu quả của đuôi phân phối.**

| Tình trạng | Câu hỏi ưu tiên | Điều dễ kết luận sai |
| :--- | :--- | :--- |
| Nhiều máu, ít thời gian | Có chấp nhận rủi ro để kịp đích không? | Cứ ít mất máu trung bình là tốt nhất |
| Ít máu, đủ thời gian | Có phương án tránh chắc chắn sát thương không? | Bấm tốt chắc chắn vượt qua mọi loại nguy hiểm |
| Còn pin nhưng chưa biết gió | Kết quả quét có đổi lựa chọn không? | Mọi thông tin mới đều đáng trả mọi giá |
| Đã quét biết có gió | Có thể thích nghi thế nào trong luật đã chốt? | Xác suất thấp nghĩa là biến cố vừa thấy không hợp lệ |

## 6. Ví dụ hoàn chỉnh: nguyên mẫu luật “Ba nhịp qua cầu”

### 6.1. Mục tiêu và phạm vi

Ví dụ tự xây dựng này kiểm chứng một câu hỏi: **người chơi có thể tách lỗi thực hiện khỏi rủi ro môi trường, rồi dùng thông tin và ngân sách thời gian để chọn đường không?** Mọi con số là dữ kiện dạy học, chưa phải cân bằng đã được xác nhận.

Đây là lõi luật JavaScript chạy trong Node, có bộ lệnh minh họa và kiểm chứng. Nó hoàn chỉnh ở mức chuyển trạng thái đầu-cuối, không có đồ họa hay đo input trực tiếp. Dữ liệu `offsetSeconds` được nhập vào để mô phỏng kết quả căn nhịp; không khẳng định đã có một game hành động được chơi thử với người thật.

### 6.2. Luật của một phiên

- Có 3 đoạn cầu. Qua đủ 3 đoạn, còn ít nhất 1 máu và dùng không quá 4 đơn vị thời gian thì thắng.
- Ban đầu có 3 máu, 2 pin, thời gian đã dùng bằng 0.
- Dự báo từng đoạn lần lượt là mạnh, nhẹ, mạnh. Xác suất gió giật tương ứng là 75%, 25%, 75%.
- Gió thật của cả ba đoạn được sinh **một lần lúc tạo phiên**. Mỗi số lấy từ nguồn `[0, 1)`; có gió nếu `r < p`. Xem thông tin và quét không sinh lại gió.
- `scan`: tốn 1 pin, không tốn thời gian, tiết lộ có gió của đoạn hiện tại. Chỉ quét được một lần mỗi đoạn. Việc không tốn thời gian là lựa chọn của ví dụ, không phải quy tắc chung cho game quét thông tin.
- `detour`: đi vòng, tốn 2 thời gian, không chịu sát thương, không yêu cầu căn nhịp.
- `direct`: đi thẳng, tốn 1 thời gian. Có gió gây 1 sát thương; trượt nhịp gây thêm 1 sát thương. Trúng nhịp khi trị tuyệt đối sai lệch không quá 0,08 giây.
- Khi vượt một đoạn, cộng thời gian đã dùng và trừ sát thương trước. Nếu máu bằng 0 thì thua vì hết máu; nếu thời gian vượt 4 thì thua vì hết hạn; nếu không và đã qua đủ đoạn thì thắng. Thứ tự này áp dụng cả đoạn cuối.
- Đường vòng vẫn là hành động hợp lệ khi nó sẽ làm vượt hạn. Hệ thống phải cho thấy chi phí để hậu quả có thể dự báo; ví dụ không tự biến hành động này thành miễn phí hay từ chối sau khi đã trừ tài nguyên.
- Hành động không hợp lệ và hành động sau kết thúc bị từ chối, không thay đổi trạng thái.

Sơ đồ dưới đây cho thấy thông tin xuất hiện ở đâu so với quyết định và thời điểm chốt kết quả. Nhánh quét quay lại lựa chọn trên cùng gió thật, không quay về bước sinh kịch bản.

```mermaid
flowchart TD
    A["Sinh gió thật một lần cho ba đoạn"] --> B["Hiện dự báo và tài nguyên hiện tại"]
    B --> C{"Chọn hành động"}
    C -->|"Quét hợp lệ"| D["Trừ pin và tiết lộ gió hiện tại"]
    D --> C
    C -->|"Đi vòng"| E["Cộng hai thời gian, không sát thương"]
    C -->|"Đi thẳng"| F["Đọc sai lệch nhịp và gió đã chốt"]
    F --> G["Tách sát thương gió và sát thương nhịp"]
    G --> H["Cộng thời gian và cập nhật máu"]
    E --> I{"Hết máu, quá hạn hoặc đủ đoạn?"}
    H --> I
    I -->|"Còn chơi"| B
    I -->|"Đã kết thúc"| J["Chốt kết quả và khóa hành động"]
```

### 6.3. Mã tự chứa và kiểm chứng đầu-cuối

Lưu khối sau vào một tệp JavaScript khi tự thực hành và chạy bằng Node. Bộ dữ liệu cố định chỉ phục vụ kiểm chứng; một bản triển khai chơi lại cần nguồn số và chính sách lưu trạng thái thích hợp.

```javascript
"use strict";

const FORECASTS = Object.freeze([
  { label: "mạnh", probability: 0.75 },
  { label: "nhẹ", probability: 0.25 },
  { label: "mạnh", probability: 0.75 }
]);
const TIMING_WINDOW = 0.08;
const DEADLINE = 4;

function makeTape(values) {
  let cursor = 0;
  return () => {
    if (cursor >= values.length) throw new Error("Thiếu mẫu ngẫu nhiên");
    return values[cursor++];
  };
}

function createGame(random) {
  if (typeof random !== "function") throw new TypeError("Cần nguồn số");
  // Sinh toàn bộ kịch bản trước; không lấy thêm mẫu khi xem hay hành động.
  const sectors = FORECASTS.map((forecast) => {
    const roll = random();
    if (!Number.isFinite(roll) || roll < 0 || roll >= 1) {
      throw new RangeError("Mẫu phải thuộc [0, 1)");
    }
    return { ...forecast, gust: roll < forecast.probability };
  });
  let state = {
    sector: 0, health: 3, battery: 2, elapsed: 0,
    phase: "playing", reason: null, revealed: null, history: []
  };

  function observe() {
    const current = state.phase === "playing" ? sectors[state.sector] : null;
    return {
      sector: current ? state.sector + 1 : null,
      crossed: state.sector,
      health: state.health,
      battery: state.battery,
      elapsed: state.elapsed,
      deadline: DEADLINE,
      phase: state.phase,
      reason: state.reason,
      forecast: current ? current.label : null,
      gustProbability: current ? current.probability : null,
      knownGust: current ? state.revealed : null,
      // Lịch sử chỉ chứa gió của đoạn đã giải quyết, hoặc kết quả scan đã mua.
      history: state.history.map((event) => ({ ...event }))
    };
  }

  function reject(reason) {
    return { accepted: false, reason, view: observe() };
  }

  function act(command) {
    if (state.phase !== "playing") return reject("SESSION_FINISHED");
    if (!command || typeof command !== "object" || Array.isArray(command)) {
      return reject("INVALID_COMMAND");
    }
    const current = sectors[state.sector];

    if (command.type === "scan") {
      if (state.revealed !== null) return reject("ALREADY_SCANNED");
      if (state.battery === 0) return reject("NO_BATTERY");
      state = {
        ...state, battery: state.battery - 1, revealed: current.gust,
        history: [...state.history, {
          type: "scanned", sector: state.sector + 1, gust: current.gust
        }]
      };
      return { accepted: true, event: "SCANNED", view: observe() };
    }

    if (command.type !== "direct" && command.type !== "detour") {
      return reject("UNKNOWN_ACTION");
    }
    if (command.type === "direct" && !Number.isFinite(command.offsetSeconds)) {
      return reject("INVALID_TIMING");
    }
    const direct = command.type === "direct";
    const timingHit = direct
      ? Math.abs(command.offsetSeconds) <= TIMING_WINDOW
      : null;
    const windDamage = direct && current.gust ? 1 : 0;
    const timingDamage = direct && !timingHit ? 1 : 0;
    const damage = windDamage + timingDamage;
    const elapsed = state.elapsed + (direct ? 1 : 2);
    const health = Math.max(0, state.health - damage);
    const crossed = state.sector + 1;
    const event = {
      type: "crossed", sector: crossed, route: command.type,
      gust: current.gust, timingHit, windDamage, timingDamage,
      elapsed, health
    };
    let phase = "playing";
    let reason = null;
    if (health === 0) {
      phase = "lost";
      reason = "HEALTH";
    } else if (elapsed > DEADLINE) {
      phase = "lost";
      reason = "TIME";
    } else if (crossed === sectors.length) {
      phase = "won";
    }
    state = {
      ...state, sector: crossed, health, elapsed, phase, reason,
      revealed: null, history: [...state.history, event]
    };
    return { accepted: true, event: { ...event }, view: observe() };
  }
  return Object.freeze({ observe, act });
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}
function unchangedAfter(game, command) {
  const before = JSON.stringify(game.observe());
  const result = game.act(command);
  assert(!result.accepted, "Lệnh phải bị từ chối");
  assert(JSON.stringify(game.observe()) === before, "Lệnh lỗi làm đổi trạng thái");
}

// Kịch bản gió: có, không, có. Không hề tạo lại khi quét.
let draws = 0;
const tape = makeTape([0.2, 0.9, 0.4]);
const game = createGame(() => { draws += 1; return tape(); });
assert(draws === 3, "Mỗi đoạn cần đúng một mẫu");
assert(game.observe().knownGust === null, "Lộ gió trước khi quét");
unchangedAfter(game, { type: "direct", offsetSeconds: NaN });
unchangedAfter(game, { type: "teleport" });
assert(game.act({ type: "scan" }).view.knownGust === true, "Quét sai");
unchangedAfter(game, { type: "scan" });
let result = game.act({ type: "detour" });
assert(result.view.health === 3 && result.view.elapsed === 2, "Sai đường vòng");
assert(result.view.knownGust === null, "Thông tin quét cũ còn hiệu lực");
result = game.act({ type: "direct", offsetSeconds: 0.06 });
assert(result.view.health === 3 && result.view.elapsed === 3, "Sai đoạn 2");
result = game.act({ type: "direct", offsetSeconds: 0.12 });
assert(result.event.windDamage === 1 && result.event.timingDamage === 1,
  "Không phân biệt được hai nguồn sát thương");
assert(result.view.phase === "won" && result.view.health === 1,
  "Phải thắng với 1 máu ở thời gian 4");
unchangedAfter(game, { type: "direct", offsetSeconds: 0 });
assert(draws === 3, "Quan sát hoặc hành động đã sinh lại gió");

// Cùng gió nhưng đổi thực hiện: bấm chuẩn vẫn chịu gió, không chịu lỗi nhịp.
const precise = createGame(makeTape([0.2, 0.9, 0.4]));
precise.act({ type: "detour" });
precise.act({ type: "direct", offsetSeconds: -0.08 });
result = precise.act({ type: "direct", offsetSeconds: 0.08 });
assert(result.view.phase === "won" && result.view.health === 2,
  "Cả hai biên nhịp phải được chấp nhận");

// Dù không có gió, trả quá nhiều thời gian vẫn thua.
const late = createGame(makeTape([0.99, 0.99, 0.99]));
late.act({ type: "detour" });
late.act({ type: "detour" });
result = late.act({ type: "direct", offsetSeconds: 0 });
assert(result.view.phase === "lost" && result.view.reason === "TIME",
  "Không được thắng sau hạn dù đã qua đủ đoạn");

// Hết máu ở đoạn cuối được xét trước điều kiện về đích.
const fragile = createGame(makeTape([0, 0, 0]));
fragile.act({ type: "direct", offsetSeconds: 0 });
fragile.act({ type: "direct", offsetSeconds: 0 });
result = fragile.act({ type: "direct", offsetSeconds: 0 });
assert(result.view.phase === "lost" && result.view.reason === "HEALTH",
  "Không được cho thắng khi máu đã bằng 0");

// Quét hết pin ở hai đoạn, đoạn tiếp theo phải giữ nguyên khi quét bị từ chối.
const scanner = createGame(makeTape([0.99, 0.99, 0.99]));
for (let i = 0; i < 2; i += 1) {
  scanner.act({ type: "scan" });
  scanner.act({ type: "direct", offsetSeconds: 0 });
}
unchangedAfter(scanner, { type: "scan" });
const projection = scanner.observe();
projection.history[0].gust = "modified outside";
assert(scanner.observe().history[0].gust !== "modified outside",
  "Dữ liệu quan sát đang cho sửa ngược trạng thái");

console.log("PASS: luật, thông tin, căn nhịp, tài nguyên và kết thúc");
console.log(JSON.stringify(game.observe(), null, 2));
```

### 6.4. Đọc một đường đi cụ thể

| Bước | Thông tin trước hành động | Lựa chọn | Thay đổi được xác nhận |
| :--- | :--- | :--- | :--- |
| Khởi tạo | Đoạn 1 dự báo mạnh; chưa biết gió thật | Chưa chọn | 3 máu, 2 pin, thời gian 0 |
| Quét đoạn 1 | Kết quả quét: có gió | Dùng 1 pin | Còn 1 pin; gió không thay đổi |
| Qua đoạn 1 | Biết có gió, còn đủ thời gian đi vòng một lần | `detour` | 3 máu, thời gian 2 |
| Qua đoạn 2 | Dự báo nhẹ, chưa quét; sai lệch 0,06 | `direct` | Gió thật không có; trúng nhịp; 3 máu, thời gian 3 |
| Qua đoạn 3 | Dự báo mạnh, chưa quét; sai lệch 0,12 | `direct` | Gió thật có và trượt nhịp: mất 2 máu; thời gian 4; thắng với 1 máu |

Ở đoạn 3, đi vòng sẽ làm tổng thời gian bằng 5 nên thua theo luật. Pin còn lại không tự giải quyết hạn thời gian. Việc quét ở thời điểm này có thể xác nhận nguy hiểm, nhưng không mở thêm một đường vòng kịp hạn; giá trị hành động của nó thấp hơn trường hợp còn đủ ngân sách thời gian.

Không suy từ đường đi thắng này rằng chiến thuật đã tối ưu. Nó chỉ xác nhận một chuỗi cụ thể có kết quả nhất quán. Để đánh giá lựa chọn cần so nhiều tình huống, xác định mục tiêu tối ưu và có mô hình về khả năng thực hiện thay vì giả định mọi người luôn bấm chuẩn.

### 6.5. Vì sao cấu trúc này tách được bốn yếu tố?

1. **Phân biệt kỹ năng với gió:** sự kiện ghi `windDamage` và `timingDamage` riêng. Giữ cùng dữ kiện gió, sửa sai lệch nhịp tạo ra thay đổi có thể truy nguyên.
2. **Chiến thuật có đánh đổi:** đường vòng tránh sát thương nhưng tốn thời gian gấp đôi. Với hạn 4 cho ba đoạn, không thể luôn đi vòng mà thắng.
3. **Thông tin có chi phí và phạm vi:** quét dùng pin, không đổi kịch bản và chỉ tiết lộ đoạn hiện tại. Chuyển đoạn xóa thông tin cũ, kể cả khi hai dự báo liên tiếp trông giống nhau.
4. **May rủi có thể kiểm chứng:** nguồn số được truyền vào, nên ca thử không phụ thuộc vận may của lần chạy. Mẫu bằng ngưỡng `p` không sinh gió vì luật dùng `<`, không phải `<=`.
5. **Kết quả không bị trình bày chi phối:** điểm kết thúc nằm trong lõi luật. Một giao diện sau này chỉ đọc sự kiện và trạng thái, không tăng máu hay đổi thắng/thua ở callback âm thanh.

### 6.6. Từ lõi kiểm thử sang nguyên mẫu chơi được

Bản giao diện cần thêm bộ điều khiển phát tín hiệu, nhận dấu thời gian đầu vào và tính `offsetSeconds` bằng cùng hệ thời gian. Không truyền tùy ý một cờ “bấm tốt” từ hoạt ảnh hoàn tất nếu muốn kiểm tra khả năng căn nhịp thực tế.

Cần chốt người chơi được xem chi phí và xác suất trước lúc cam kết ở đâu, sự kiện có gió hiển thị thế nào và khi nào cho bắt đầu phiên mới. Không dùng cùng một thông báo “thất bại” cho mất máu vì gió và mất máu vì trượt nhịp. Ví dụ: “Gió giật: −1. Trượt nhịp: −1. Còn 1 máu.” là phản hồi có dấu vết hơn “Bạn không đủ kỹ năng”.

Nếu dùng RNG có seed trong engine, cùng seed giúp tái lập chuỗi trong điều kiện thuật toán, trạng thái và thứ tự lấy mẫu phù hợp. Thay đổi phiên bản, thay số lần gọi hoặc dùng một RNG chung cho hiệu ứng có thể làm lệch chuỗi. Không coi một seed đơn lẻ là toàn bộ bản ghi phát lại; còn cần phiên bản luật, trạng thái ban đầu và chuỗi hành động. Godot mô tả seed và state trong tài liệu [RandomNumberGenerator](https://docs.godotengine.org/en/stable/classes/class_randomnumbergenerator.html).

## 7. Chơi thử để biết yếu tố nào thật sự chi phối

Một nguyên mẫu nhiều yếu tố rất dễ tạo kết luận sai nếu chỉ ghi “thắng/thua”. Hãy bắt đầu bằng vài câu hỏi nhỏ và dấu vết tương ứng.

| Câu hỏi | Dấu vết cần có | Kết luận phải tránh |
| :--- | :--- | :--- |
| Người chơi đọc hiểu gió trước lúc chọn không? | Cách họ giải thích dự báo, thời điểm nhìn/quét, hành động sau đó | Bấm đường thẳng nghĩa là chắc chắn không hiểu xác suất |
| Luyện tập có cải thiện phần thực hiện không? | Phân bố sai lệch nhịp qua các lượt cùng điều kiện | Thắng nhiều hơn chỉ có thể do kỹ năng tăng |
| Quét có thay đổi phương án không? | Trạng thái trước quét, kết quả quét, đường chọn sau quét | Bấm quét nhiều nghĩa là thông tin có ích |
| Rủi ro có lấn át quyền tác động không? | Gió, sai lệch, tài nguyên, lựa chọn và lý do người thử nêu | Một lần thua bất lợi đủ chứng minh RNG hỏng |
| Một phương án có thống trị trong mọi trạng thái thử không? | Chi phí và kết quả của các phương án ở cùng dữ kiện | Phương án được chọn nhiều chắc chắn là lỗi cân bằng |

Nên tách các phiên **kiểm thử luật với chuỗi cố định** khỏi các phiên **đánh giá trải nghiệm với người chơi**. Chuỗi cố định hữu ích để cô lập một lỗi; chơi đi chơi lại cùng chuỗi có thể làm người thử nhớ đáp án và thay đổi lượng thông tin họ có.

Khi so hai cấu hình, ghi cả trạng thái ban đầu, cấu hình thiết bị, khả năng đã học từ lần trước và phiên bản luật. Nếu dùng cùng các kịch bản để so chính sách tự động, việc đánh cặp giúp giảm nhiễu tình huống. Với người thật, phải xét hiệu ứng học và thứ tự trải nghiệm, không mặc định “cùng seed” đã loại bỏ mọi yếu tố gây nhiễu.

Mọi tỷ lệ thành công cần có mẫu số và định nghĩa. “7/10 lượt qua đoạn không mất máu” khác “7/10 người hiểu lý do sát thương”. Tỷ lệ bấm trúng cũng không phải xác suất thắng phiên vì thắng còn tùy đường đi, gió và ngân sách.

## Lỗi thường gặp và cách sửa

| Cách làm hoặc kết luận sai | Hệ quả | Cách điều chỉnh |
| :--- | :--- | :--- |
| Dùng cùng thông báo cho gió và lỗi input | Người chơi không biết cải thiện thao tác hay thay chiến thuật | Tách nguồn hệ quả trong sự kiện và phản hồi |
| Quét rồi sinh lại biến cố trước khi qua cầu | Thông tin vừa mua không còn đúng; mất niềm tin vào luật | Gắn kết quả với mã đoạn và giữ tới khi đoạn được giải quyết |
| Đổi xác suất sau khi người chơi chọn nhưng không công bố cơ chế | Lựa chọn không còn dựa trên hợp đồng đã cho | Chốt thời điểm cập nhật và hiển thị luật thật trước cam kết |
| Tăng phần thưởng lớn nhưng bỏ qua ngưỡng hết máu | Kỳ vọng cao che mất xác suất kết thúc phiên | So cả khả năng sống sót, chi phí và điều kiện mục tiêu |
| Cho RNG phục vụ cả mưa trang trí và luật bằng cùng thứ tự gọi tùy khung hình | Tắt hiệu ứng làm thay đổi kịch bản kiểm thử | Tách luồng hoặc lưu biến cố; giữ cơ chế replay có phiên bản |
| Cho đường an toàn vừa rẻ hơn, nhanh hơn, không có chi phí khác | Các phương án còn lại khó có lý do được chọn | Kiểm tra quan hệ thống trị theo trạng thái, rồi sửa đúng đánh đổi mong muốn |
| Đánh giá người chơi chỉ bằng kết quả một phiên | Nhầm vận may, thông tin có trước và kỹ năng | Đọc dấu vết theo yếu tố và dùng nhiều tình huống phù hợp |

Không phải mọi khác biệt giữa lựa chọn đều cần được cân bằng về tỷ lệ chọn. Một lựa chọn tốt trong tình huống hiếm vẫn có thể cần thiết. Mục tiêu là có lý do rõ để chọn, không phải ép thống kê mọi nút thành 50/50.

## Bài thực hành

### Bài 1. Phân loại nguồn bất định

Một màn có các mô tả sau:

- A: Mỗi phiên xáo một túi gồm hai thẻ gió và hai thẻ yên; mỗi đoạn rút một thẻ không hoàn lại.
- B: Người chơi chưa biết cửa mở theo mẫu trái–phải–phải lặp lại.
- C: Trước mỗi đoạn, hệ thống hiển thị biển báo góc rẽ rồi người chơi điều khiển nhân vật.
- D: Người chơi chọn nhảy; sau đó hệ thống lấy một mẫu để quyết định sàn có sụp không.

Với mỗi mô tả, chỉ ra điều gì là ngẫu nhiên, điều gì là thiếu thông tin, người chơi có thể phản ứng trước hay chỉ sau cam kết. Riêng A, nếu hai thẻ đầu đều là gió, nêu khả năng gió ở lần rút tiếp theo theo đúng túi đã mô tả.

### Bài 2. Tính mà không nhầm kỳ vọng với an toàn

Đường thẳng gây 1 sát thương khi có gió và 1 sát thương khi trượt nhịp. Giả sử `p = 0,4`, `q = 0,75`, hai biến độc lập trong bài tập này.

1. Tính sát thương kỳ vọng và xác suất nhận đủ 2 sát thương.
2. Tính xác suất không chịu sát thương.
3. Một người còn 1 máu, đủ thời gian đi vòng không mất máu: so sánh cơ hội sống sót qua riêng đoạn này của hai đường. Không kết luận về cả phiên khi chưa có trạng thái các đoạn sau.

### Bài 3. Đối chiếu thông tin và replay

Dùng đúng luật “Ba nhịp qua cầu”, nguồn số `[0.75, 0.25, 0.74]`.

1. Viết gió thật của ba đoạn theo phép so sánh `<`.
2. Bắt đầu phiên; quét đoạn 1 hai lần; đi thẳng với sai lệch 0; quét đoạn 2; đi vòng; quét đoạn 3; đi thẳng với sai lệch −0,08.
3. Lập bảng pin, máu, thời gian, số đoạn đã qua và trạng thái sau mỗi lệnh. Chỉ ra lệnh nào bị từ chối và vì sao. Tính cả trường hợp pin hết trước quét cuối.

### Bài 4. Thiết kế chính sách dùng thông tin

Một nguyên mẫu độc lập có **hai đoạn cầu**, bắt đầu với 1 máu, 1 pin và thời gian 0; phải qua cả hai với máu lớn hơn 0 và thời gian không quá 3. Gió mỗi đoạn độc lập, xác suất 50%, được tạo một lần trước phiên nhưng chưa lộ. Người chơi luôn căn nhịp đúng. Đi thẳng tốn 1 thời gian và mất 1 máu nếu có gió; đi vòng tốn 2 thời gian, không mất máu. Quét tốn 1 pin, không tốn thời gian, chỉ tiết lộ đoạn hiện tại và không đổi gió. Hết máu hoặc vượt hạn là thua, kể cả ở đoạn cuối.

So sánh hai chính sách đã chốt trước phiên:

- **A:** không quét; đi thẳng đoạn 1 rồi đi vòng đoạn 2 nếu còn chơi.
- **B:** quét đoạn 1. Nếu có gió, đi vòng rồi đi thẳng; nếu không có gió, đi thẳng rồi đi vòng. Không quét đoạn 2.

1. Lập bảng cho cả bốn cặp gió, ghi kết quả và thời gian kết thúc của mỗi chính sách; dừng ghi hành động ngay khi phiên đã thua.
2. Tính xác suất thắng của A và B theo đúng mô hình, rồi giải thích phần cải thiện đến từ yếu tố nào.
3. Nêu vì sao B vẫn có thể thua dù thông tin quét chính xác. Đề xuất các trường dữ liệu cần lưu để phân biệt lỗi lấy mẫu, lỗi chính sách và lỗi thực hiện khi phát triển bản có căn nhịp thật.

<details>
<summary>Gợi ý đối chiếu Bài thực hành 1–4</summary>

**Bài 1:** A có xáo ngẫu nhiên và thông tin chưa biết về thứ tự. Rút không hoàn lại làm xác suất phụ thuộc các thẻ đã rút; sau hai thẻ gió, hai thẻ còn lại đều yên, nên lần tiếp theo có xác suất gió 0. Không áp dụng kết luận “mỗi đoạn vẫn 50%” của mô hình độc lập. B là bất định do chưa biết quy luật cố định, không nhất thiết có RNG. C cung cấp thông tin tình huống trước thao tác, tạo cơ hội đọc biển rồi phản ứng; mô tả chưa nói việc đặt góc rẽ có ngẫu nhiên hay không. D đặt lấy mẫu sau cam kết nhảy; người chơi chỉ có thể cân nhắc rủi ro trước đó và phản ứng sau khi kết quả đã lộ nếu còn phương án.

**Bài 2:** Kỳ vọng `0,4 + 0,25 = 0,65` sát thương. Với giả định độc lập đã cho, xác suất chịu 2 là `0,4 × 0,25 = 0,10`. Xác suất không mất máu là `(1 − 0,4) × 0,75 = 0,45`. Với 1 máu, mọi kết quả mất ít nhất 1 đều làm hết máu, nên xác suất sống qua đường thẳng là 45%. Đường vòng cho 100% sống qua sát thương của riêng đoạn theo luật, nhưng kết luận rằng nó tốt hơn cho cả phiên còn phải xét hạn thời gian và trạng thái sau đó.

**Bài 3:** Gió thật là không, không, có. Mẫu bằng ngưỡng không thỏa `<`, còn `0,74 < 0,75`.

| Sau lệnh | Chấp nhận? | Pin | Máu | Thời gian | Đã qua | Trạng thái |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| Tạo phiên | Có | 2 | 3 | 0 | 0 | `playing` |
| Quét đoạn 1 | Có, biết không gió | 1 | 3 | 0 | 0 | `playing` |
| Quét đoạn 1 lần hai | Không, đã quét | 1 | 3 | 0 | 0 | `playing` |
| Đi thẳng, lệch 0 | Có | 1 | 3 | 1 | 1 | `playing` |
| Quét đoạn 2 | Có, biết không gió | 0 | 3 | 1 | 1 | `playing` |
| Đi vòng | Có | 0 | 3 | 3 | 2 | `playing` |
| Quét đoạn 3 | Không, hết pin | 0 | 3 | 3 | 2 | `playing` |
| Đi thẳng, lệch −0,08 | Có, trúng nhịp nhưng có gió | 0 | 2 | 4 | 3 | `won` |

Hai lần quét bị từ chối không lấy thêm mẫu và không đổi tài nguyên. Thông tin quét của đoạn cũ không truyền sang đoạn mới.

**Bài 4:** Mỗi cặp có xác suất 25% theo hai biến độc lập và xác suất đã cho. Chữ đầu là gió đoạn 1; chữ sau là gió đoạn 2. Đi vòng tránh sát thương của đoạn đó chứ không thay kết quả gió đã tạo.

| Gió đoạn 1 / 2 | Chính sách A | Thời gian A khi kết thúc | Chính sách B | Thời gian B khi kết thúc |
| :--- | :--- | ---: | :--- | ---: |
| Có / Có | Đi thẳng đoạn 1, hết máu, thua | 1 | Quét; đi vòng đoạn 1; đi thẳng đoạn 2, hết máu, thua | 3 |
| Có / Không | Đi thẳng đoạn 1, hết máu, thua | 1 | Quét; đi vòng đoạn 1; đi thẳng đoạn 2, thắng | 3 |
| Không / Có | Đi thẳng đoạn 1; đi vòng đoạn 2, thắng | 3 | Quét; đi thẳng đoạn 1; đi vòng đoạn 2, thắng | 3 |
| Không / Không | Đi thẳng đoạn 1; đi vòng đoạn 2, thắng | 3 | Quét; đi thẳng đoạn 1; đi vòng đoạn 2, thắng | 3 |

A thắng 2/4 = **50%**; B thắng 3/4 = **75%**. Mức tăng là **25 điểm phần trăm**, không phải 25% tương đối. Trong phép so này kỹ năng thực hiện giữ cố định và phân phối gió không đổi; quét làm chính sách chọn đúng vị trí dành cho một lần đi vòng. B không xóa may rủi: khi cả hai đoạn có gió, một lần đi thẳng vẫn gây hết máu, còn hai lần đi vòng sẽ vượt hạn 3. Đây là kết luận cho hai chính sách và mô hình đã nêu, không phải bằng chứng rằng mọi lượt quét đều đáng mua trong mọi game.

Dấu vết tối thiểu nên có mã phiên và phiên bản luật; gió đã chốt theo mã đoạn; hành động và thông tin được lộ trước cam kết; pin trước/sau; sai lệch nhịp nếu có; sát thương gió/nhịp riêng; thời gian, máu và lý do kết thúc. Dữ liệu gió bí mật chỉ được lưu ở nơi kiểm thử hoặc thành phần có thẩm quyền thích hợp, không trả trước cho giao diện người chơi. Nhờ vậy có thể phân biệt sai do quét đổi gió, chính sách cố chọn đường trễ và người chơi thực hiện khác dự kiến.

</details>

## Câu hỏi tự kiểm tra

1. Một chuỗi cửa có quy luật cố định nhưng người chơi chưa biết có nhất thiết là may rủi do RNG không? Điều gì sẽ thay đổi khi họ học được quy luật?
2. Tại sao công thức sát thương kỳ vọng `p + (1 - q)` không cần giả định độc lập, trong khi phép nhân để tính cùng có gió và trượt nhịp lại cần điều kiện bổ sung?
3. Vì sao sinh lại gió sau khi đã quét làm thay đổi hợp đồng thông tin, ngay cả khi xác suất hiển thị vẫn giữ nguyên?
4. Cùng seed nhưng khác phiên bản thuật toán hoặc thứ tự gọi RNG có bảo đảm cùng bản phát lại không? Cần ghi thêm gì?
5. Nếu một nhóm bấm trúng 80% trong phiên thử, có thể gán chắc chắn mỗi lượt tương lai của mọi người là một phép thử độc lập với xác suất 80% không? Vì sao?
6. Một thông tin được tiết lộ chính xác có luôn làm tăng xác suất thắng không? Nêu điều kiện để thông tin có giá trị cho quyết định thay vì chỉ giúp giải thích kết quả.

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Không.** Đó có thể là bất định do thiếu hiểu biết về một hệ thống xác định. Khi đã học quy luật, người chơi dự đoán được cửa; luật không đổi nhưng lượng thông tin và yêu cầu nhận thức đã khác.
2. **Kỳ vọng của tổng bằng tổng kỳ vọng** của hai biến chỉ báo, kể cả khi chúng phụ thuộc. Xác suất giao hai biến phải dùng xác suất có điều kiện; chỉ khi độc lập mới thay được bằng tích hai xác suất biên. Gió làm khó căn nhịp có thể khiến giả định độc lập không phù hợp.
3. **Lượt quét đã mua thông tin về một đối tượng cụ thể.** Sinh lại gió trước khi giải quyết đoạn khiến kết quả quét không còn mô tả đối tượng mà người chơi cam kết đối mặt. Giữ cùng phân phối không giữ được cùng sự kiện; cần giữ gió theo mã đoạn hoặc công bố rõ một luật khác trước khi chọn.
4. **Không bảo đảm.** Chuỗi còn phụ thuộc thuật toán, trạng thái ban đầu và thứ tự/số lần lấy mẫu. Cần giữ phiên bản luật và thuật toán, snapshot hoặc trạng thái RNG hợp lệ, cùng chuỗi hành động; nếu ghi biến cố đã sinh thì vẫn phải đối chiếu đúng đoạn và thứ tự áp dụng.
5. **Không.** 80% là thống kê của nhóm, điều kiện và mẫu số đã quan sát; chưa chứng minh sự đồng nhất giữa người, thiết bị hay tính độc lập theo thời gian. Học tập, mệt mỏi hoặc độ trễ có thể đổi kết quả; chỉ dùng `q = 0,8` khi nêu rõ đó là giả định mô hình, không phải bảo đảm từng lượt.
6. **Không luôn tăng.** Thông tin phải đến trước quyết định còn có thể thay đổi, và sự thích nghi phải đem lợi ích đủ lớn so với chi phí cùng giới hạn. Nếu mọi lựa chọn đều dẫn đến thua trong trạng thái hiện tại, thông tin có thể giúp hiểu nguyên nhân nhưng không tự tạo một đường thắng.

</details>

## Checklist nghiệm thu phối hợp kỹ năng và bất định

- [ ] Mô tả riêng hành động, chất lượng thực hiện, biến ngẫu nhiên và thông tin người chơi có trước lựa chọn.
- [ ] Ghi rõ nguồn số, miền mẫu, phép so sánh ngưỡng và thời điểm lấy mẫu cho từng biến cố.
- [ ] Xác nhận quan sát/quét lại không sinh lại biến cố đã chốt hoặc làm mất hiệu lực thông tin đã mua.
- [ ] Chốt chi phí, phạm vi, số lần quét và thời điểm thông tin hết hiệu lực khi chuyển đoạn.
- [ ] Kiểm tra cả hai biên cửa sổ nhịp và từ chối dữ liệu thời gian không hữu hạn mà không đổi trạng thái.
- [ ] Ghi sát thương do gió và do thực hiện riêng để phản hồi giải thích đúng nguyên nhân.
- [ ] So phương án bằng máu, thời gian và khả năng kết thúc, không chỉ bằng sát thương kỳ vọng.
- [ ] Nêu rõ giả định độc lập trước mọi phép nhân xác suất; không coi tỷ lệ của một nhóm thử là bảo đảm từng lượt.
- [ ] Có ca cố định cho thắng sát hạn, hết máu ở đoạn cuối, quá hạn và đầu vào sau kết thúc.
- [ ] Kiểm tra replay với phiên bản luật, trạng thái và thứ tự hành động; không dựa vào một seed trần.
- [ ] Tách kết quả kiểm chứng lõi luật khỏi kết luận trải nghiệm; phiên chơi thật ghi thiết bị, điều kiện, mẫu số và hiệu ứng học.

## Ghi nhớ

Kỹ năng, chiến thuật, may rủi và thông tin tác động qua quan hệ nhân quả chứ không qua bốn nhãn trang trí. Hãy xác định người chơi biết gì **trước** lựa chọn, kiểm soát gì **khi** thực hiện và nhận được giải thích gì **sau** kết quả.

Một nguyên mẫu tốt cho việc học không chỉ có lần chơi thắng. Nó cho phép tái tạo ca biên, tách nguồn hệ quả, đổi từng yếu tố có chủ đích và nhận ra lúc nào dữ liệu hiện có chưa đủ để kết luận về trải nghiệm.

## Tài liệu tham khảo

- [Hunicke, LeBlanc và Zubek — MDA: A Formal Approach to Game Design and Game Research](https://aaai.org/papers/ws04-04-001-mda-a-formal-approach-to-game-design-and-game-research/): khung gốc để nối cơ chế, hành vi phát sinh và trải nghiệm; các luật cầu và số liệu trong bài là ví dụ riêng, không phải kết quả từ bài báo.
- [Godot Engine — RandomNumberGenerator](https://docs.godotengine.org/en/stable/classes/class_randomnumbergenerator.html): tra seed, state và việc tái lập chuỗi giả ngẫu nhiên khi xây kiểm thử cho game.
- [Unity — Random.Range](https://docs.unity.com/en-us/engine/6000.5/script-reference/unityengine/random/range): đối chiếu quy tắc biên của overload số nguyên và số thực khi thay nguồn số. API trong ví dụ tự quy định `[0, 1)`; không được mặc định mọi engine có cùng quy ước.
