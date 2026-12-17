# Sản phẩm, dịch vụ, dự án và sự khác nhau về cách tạo giá trị

> **Trọng tâm bài học:** Phân biệt sản phẩm, dịch vụ và dự án bằng đối tượng quản lý, cách tạo giá trị và trách nhiệm sau bàn giao. **Nguyên tắc cốt lõi:** Đầu ra đúng kế hoạch chỉ là một mắt xích; phải kiểm chứng kết quả người dùng, chất lượng phục vụ và khả năng duy trì giá trị trong hoàn cảnh thật.

## Mục tiêu học tập

- Phân biệt ba góc nhìn sản phẩm, dịch vụ và dự án trong cùng một tình huống mà không ép chúng loại trừ nhau.
- Viết một giả thuyết giá trị có đối tượng, hoàn cảnh, kết quả mong muốn và cách hiện tại để so sánh.
- Phân loại đầu ra, kết quả sử dụng và tác động; lựa chọn thước đo có mẫu số, thời gian quan sát và chỉ số bảo vệ.
- Xác định ranh giới giải pháp, điều kiện kết thúc dự án và người nhận trách nhiệm vận hành sau bàn giao.
- Thiết kế quy tắc nghiệm thu cho hành trình bình thường và ít nhất một ngoại lệ làm đứt chuỗi giá trị.

Một ứng dụng đã được phát hành có thể hoạt động đúng yêu cầu nhưng vẫn không giúp khách hàng giải quyết vấn đề đáng kể. Ngược lại, một dịch vụ đang phục vụ khách hàng tốt có thể chưa cần ứng dụng riêng. Để quản lý sản phẩm, cần xác định mình đang chịu trách nhiệm cho **giá trị nào, cho ai và trong bao lâu**, thay vì bắt đầu từ danh sách tính năng hoặc kế hoạch xây dựng.

Bài học này thuộc phần **Tổng quan sản phẩm** của module **PRODUCT_MANAGEMENT**. Đây là nền tảng để xác định vấn đề người dùng, kiểm chứng giả thuyết, định vị sản phẩm, ưu tiên tính năng, lập lộ trình, ra mắt và điều chỉnh hướng phát triển bằng số liệu.

## 1. Ba khái niệm trả lời ba nhóm câu hỏi

### 1.1. Sản phẩm: một giải pháp được cung cấp để tạo giá trị

Trong quản lý sản phẩm, **sản phẩm** là một giải pháp được tổ chức cung cấp cho một nhóm người dùng hoặc khách hàng nhằm đáp ứng nhu cầu hay giải quyết một vấn đề. Giải pháp có thể là vật hữu hình, phần mềm, nội dung số, một dịch vụ được đóng gói hoặc sự kết hợp của nhiều thành phần.

Để hiểu một sản phẩm, cần nhìn thấy ít nhất:

- **Nhóm được phục vụ:** Ai sử dụng, ai chọn mua, ai trả tiền?
- **Vấn đề và hoàn cảnh:** Họ đang cố hoàn thành việc gì, ở thời điểm nào?
- **Lời hứa giá trị:** Kết quả nào sẽ tốt hơn so với cách họ đang dùng?
- **Giải pháp:** Những khả năng và trải nghiệm nào cùng tạo ra kết quả đó?
- **Cách duy trì:** Tổ chức có thể cung cấp, hỗ trợ và cải tiến giải pháp ra sao?

Ví dụ, một công cụ quản lý lịch hẹn cho tiệm tóc có thể hứa giúp chủ tiệm giảm công việc nhắn tin qua lại và giúp khách chọn giờ còn trống. Màn hình đặt lịch chỉ là một thành phần. Tính chính xác của lịch, việc xác nhận, xử lý đổi giờ và khả năng hỗ trợ khi có lỗi đều ảnh hưởng đến giá trị sản phẩm.

Sản phẩm thường được quản lý qua nhiều lần sử dụng hoặc nhiều chu kỳ cung cấp. Trách nhiệm không kết thúc khi phiên bản đầu tiên được bàn giao. Nhóm còn phải tìm hiểu mức sử dụng, chất lượng, chi phí vận hành, nhu cầu thay đổi và cả thời điểm nên ngừng cung cấp.

**Không phải sản phẩm nào cũng phải tăng trưởng mãi.** Một sản phẩm có thể phục vụ thị trường nhỏ, một nhiệm vụ nội bộ hoặc một mùa sử dụng nhất định. Điểm quan trọng là có đối tượng, lời hứa giá trị và trách nhiệm quản lý phù hợp với vòng đời của nó.

### 1.2. Dịch vụ: giá trị được tạo ra qua hoạt động phục vụ

**Dịch vụ** là hoạt động hoặc chuỗi hoạt động được thực hiện để đáp ứng nhu cầu của người nhận. Giá trị thường được tạo ra trong quá trình cung cấp và sử dụng, với sự tham gia của con người, quy trình, hệ thống và đôi khi cả người nhận dịch vụ.

Ví dụ:

- Cắt tóc theo lịch hẹn.
- Vận chuyển một kiện hàng đến người nhận.
- Hỗ trợ chủ tiệm cấu hình lịch làm việc.
- Theo dõi và xử lý sự cố cho một hệ thống đang vận hành.

Chất lượng dịch vụ phụ thuộc vào toàn bộ quá trình phục vụ. Một biểu mẫu đặt hẹn dễ dùng chưa bảo đảm khách được cắt tóc đúng giờ. Cần có người thực hiện, năng lực phục vụ, lịch chính xác, quy trình xử lý thay đổi và cách khắc phục khi lời hứa bị vi phạm.

Các dịch vụ thường phải giải quyết bài toán biến động: lượng khách thay đổi, nhu cầu mỗi khách khác nhau, nhân sự có thời gian hữu hạn và những tình huống ngoại lệ không thể dự đoán hết. Công nghệ có thể hỗ trợ tiêu chuẩn hóa và tự động hóa, nhưng không tự động loại bỏ các giới hạn này.

### 1.3. Dự án: nỗ lực có điểm kết thúc để tạo ra một thay đổi

**Dự án** là một nỗ lực tạm thời nhằm tạo ra kết quả xác định trong những ràng buộc như thời gian, ngân sách, phạm vi và chất lượng. Dự án có mục tiêu, tổ chức thực hiện và điều kiện kết thúc.

Ví dụ:

- Xây dựng và ra mắt phiên bản đầu của công cụ đặt lịch.
- Chuyển dữ liệu khách hàng từ hệ thống cũ sang hệ thống mới.
- Mở thêm một địa điểm phục vụ.
- Thiết kế lại quy trình tiếp nhận và xác nhận lịch hẹn.

Dự án là **cách tổ chức công việc tạo thay đổi**. Nó có thể tạo ra sản phẩm, nâng cấp sản phẩm, thiết lập dịch vụ hoặc cải tiến hoạt động nội bộ. Bản thân việc hoàn tất dự án chưa đủ để khẳng định khách hàng đã nhận được lợi ích mong muốn.

Đầu ra dự án cũng không nhất thiết là thứ có thể bán. Một dự án diễn tập khôi phục hệ thống có thể tạo ra quy trình, bằng chứng thử nghiệm và năng lực ứng phó tốt hơn.

## 2. So sánh đúng: không coi ba khái niệm là ba ngăn loại trừ nhau

| Góc nhìn | Sản phẩm | Dịch vụ | Dự án |
|---|---|---|---|
| Câu hỏi trung tâm | Giải pháp nào tạo giá trị cho nhóm nào? | Giá trị được cung cấp trong từng lần phục vụ như thế nào? | Cần thực hiện thay đổi nào và khi nào có thể kết thúc? |
| Đối tượng quản lý | Lời hứa giá trị, trải nghiệm và vòng đời giải pháp | Quy trình phục vụ, năng lực, chất lượng và ngoại lệ | Mục tiêu, phạm vi, nguồn lực, rủi ro và bàn giao |
| Nhịp thời gian | Theo vòng đời và những chu kỳ học hỏi, cải tiến | Theo lần phục vụ và hoạt động vận hành liên tục | Theo thời hạn hoặc điều kiện kết thúc đã xác định |
| Dấu hiệu làm tốt | Người dùng đạt kết quả có ý nghĩa; giải pháp có thể duy trì | Người nhận được phục vụ đúng lời hứa với chất lượng phù hợp | Kết quả được nghiệm thu, bàn giao và đủ điều kiện đưa vào sử dụng |
| Thay đổi | Điều chỉnh giải pháp hoặc hướng đi theo bằng chứng | Điều chỉnh quy trình, năng lực và cách xử lý tình huống | Đánh giá tác động đến cam kết, nguồn lực và kế hoạch |
| Rủi ro dễ bị bỏ qua | Xây nhiều nhưng ít người cần hoặc không duy trì nổi | Trải nghiệm thiếu nhất quán, quá tải hoặc phục hồi kém | Hoàn thành kế hoạch nhưng lợi ích sau bàn giao không xuất hiện |

Các cột thể hiện **góc nhìn chính**, không phải ranh giới tuyệt đối. Một dự án vẫn phải hướng tới lợi ích, không chỉ giao đầu ra. Một nhóm sản phẩm vẫn phải quản lý thời hạn và ngân sách. Một dịch vụ vẫn có thể được đo bằng mức sử dụng, doanh thu và kết quả người dùng.

Ba nhận định cần ghi nhớ:

1. **Sản phẩm và dịch vụ có thể chồng lấp.** Một gói hỗ trợ kỹ thuật được chuẩn hóa về đối tượng, phạm vi và giá có thể được quản lý như một sản phẩm dịch vụ.
2. **Dự án và sản phẩm khác chiều phân loại.** Một sản phẩm có thể trải qua nhiều dự án; một dự án có thể tác động đến nhiều sản phẩm.
3. **Hoạt động lặp lại không mặc nhiên là dự án.** Tiếp nhận lịch hẹn hằng ngày là vận hành. Việc thiết kế và triển khai một quy trình tiếp nhận mới có thể là dự án.

## 3. Cùng một tình huống có cả sản phẩm, dịch vụ và dự án

Xét ví dụ giả định xuyên suốt bài: một nhóm đang hỗ trợ các tiệm tóc quản lý lịch hẹn.

### 3.1. Nhìn từ phía khách hàng

Khách muốn tìm được giờ phù hợp, biết lịch đã được xác nhận và đến tiệm mà không phải chờ quá lâu. Khách không mua một cơ sở dữ liệu hay một thuật toán xếp lịch. Họ quan tâm tới kết quả của cả hành trình.

Chủ tiệm muốn bớt trao đổi thủ công, hạn chế trùng lịch và sử dụng thời gian của nhân viên hiệu quả hơn. Người trực tiếp thao tác có thể là lễ tân, trong khi người trả tiền là chủ tiệm. Nếu chỉ tối ưu trải nghiệm của chủ tiệm nhưng tăng việc nhập liệu cho lễ tân, sản phẩm có thể khó được sử dụng đều đặn.

### 3.2. Tách ba lớp trách nhiệm

| Thành phần trong tình huống | Cách nhìn phù hợp | Giá trị cần quan tâm |
|---|---|---|
| Công cụ quản lý và đặt lịch cho nhiều tiệm | Sản phẩm | Giúp các nhóm người dùng thực hiện việc đặt và quản lý hẹn tốt hơn |
| Cắt tóc theo lịch đã xác nhận | Dịch vụ của tiệm | Khách nhận được việc phục vụ đúng nhu cầu và lời hứa |
| Hỗ trợ nhập dữ liệu ban đầu cho một tiệm | Một phần dịch vụ triển khai | Tiệm bắt đầu dùng được, dữ liệu đủ chính xác |
| Xây dựng và ra mắt chức năng đổi lịch | Dự án hoặc một sáng kiến có thời hạn | Có khả năng đổi lịch đủ chất lượng để đưa vào sử dụng |
| Theo dõi lịch lỗi và hỗ trợ người dùng mỗi ngày | Vận hành sản phẩm và dịch vụ hỗ trợ | Duy trì độ tin cậy, giải quyết trở ngại khi sử dụng |

Không cần ép mỗi hàng chỉ mang một nhãn. Đợt triển khai cho một khách hàng lớn có thể vừa là một dự án bàn giao có thời hạn, vừa bao gồm nhiều hoạt động cung cấp dịch vụ. Nhãn chỉ hữu ích khi giúp làm rõ trách nhiệm và cách đánh giá.

### 3.3. Điểm bàn giao không phải điểm chấm dứt giá trị

Nhóm hoàn tất chức năng đổi lịch và đưa lên hệ thống. Dự án xây dựng có thể kết thúc sau nghiệm thu và bàn giao. Tuy nhiên, nhóm sản phẩm vẫn cần biết:

- Khách có tìm thấy và hiểu chức năng không?
- Lễ tân có nhận được thông tin cập nhật đúng lúc không?
- Lịch cũ có được giải phóng và lịch mới có còn khả dụng không?
- Quy trình tại tiệm có chấp nhận thay đổi đó không?
- Công việc thủ công có giảm hay chỉ chuyển từ người này sang người khác?

Nếu không có người nhận trách nhiệm sau bàn giao, đầu ra có thể tồn tại nhưng giá trị không được duy trì.

## 4. Giá trị: bắt đầu từ kết quả, không bắt đầu từ tính năng

### 4.1. Giá trị luôn gắn với một đối tượng và hoàn cảnh

Một cách thực hành hữu ích là mô tả giá trị bằng ba thành phần:

> Với **ai**, trong **hoàn cảnh nào**, giải pháp giúp đạt **kết quả gì tốt hơn cách hiện tại**?

Ví dụ:

> Với lễ tân của tiệm nhỏ thường nhận lịch qua nhiều kênh, công cụ tập trung lịch hẹn giúp họ xác định giờ còn trống và xác nhận lịch mà không phải đối chiếu nhiều sổ hoặc cuộc trò chuyện.

Mô tả này vẫn là một **giả thuyết giá trị** nếu chưa có bằng chứng. Nhóm cần tìm hiểu mức độ phổ biến, mức độ khó chịu của vấn đề và hiệu quả thực tế của giải pháp. Không nên biến một mô tả hợp lý thành khẳng định rằng mọi tiệm đều cần mua sản phẩm.

Cùng một tính năng có thể tạo giá trị khác nhau theo hoàn cảnh. Nhắc lịch có thể hữu ích với khách đặt trước nhiều ngày nhưng ít tác dụng với người vừa đặt và sẽ đến ngay. Phân khúc và hoàn cảnh sử dụng là phần của bài toán, không phải chi tiết thêm sau khi xây xong.

### 4.2. Lợi ích phải đi cùng chi phí và đánh đổi

Giá trị cảm nhận không chỉ là số tính năng. Người dùng cân nhắc cả:

- Tiền phải trả.
- Thời gian tìm hiểu, thiết lập và thao tác.
- Công sức thay đổi thói quen hoặc chuyển dữ liệu.
- Rủi ro mất thông tin, lịch sai hoặc không được hỗ trợ.
- Mức độ tin tưởng và khả năng kiểm soát khi có sự cố.

Có thể dùng mô hình tư duy:

**Giá trị cảm nhận = lợi ích nhận được so với tổng chi phí và đánh đổi mà người dùng chấp nhận.**

Đây không phải công thức kế toán để cộng trực tiếp tiền, phút chờ và mức lo lắng thành một con số. Nó là cách nhắc nhóm kiểm tra cả mặt được lẫn mặt mất. Một chức năng tiết kiệm một thao tác nhưng buộc người dùng học quy trình phức tạp có thể không tạo ra giá trị ròng như dự kiến.

### 4.3. Giá trị cho người dùng và giá trị cho tổ chức

Một sản phẩm cần xem xét ít nhất hai phía:

| Phía nhận giá trị | Ví dụ trong công cụ lịch hẹn | Câu hỏi kiểm chứng |
|---|---|---|
| Người dùng cuối | Khách chọn được giờ phù hợp, ít phải gọi lại | Họ hoàn thành việc đặt lịch thuận lợi hơn chưa? |
| Người sử dụng tại tiệm | Lễ tân bớt đối chiếu và sửa lịch | Công việc thực tế có giảm hay phát sinh việc mới? |
| Khách hàng trả tiền | Chủ tiệm sử dụng năng lực phục vụ hiệu quả hơn | Lợi ích có đáng để tiếp tục chi trả hoặc duy trì sử dụng? |
| Tổ chức cung cấp sản phẩm | Có nguồn lực để vận hành, hỗ trợ và cải tiến | Nguồn thu hoặc lợi ích nội bộ có cân đối được chi phí và rủi ro? |

Tăng doanh thu không tự động đồng nghĩa với tạo giá trị bền vững. Nếu sản phẩm hứa nhiều nhưng phục vụ kém, chi phí hỗ trợ và tỷ lệ rời bỏ có thể tăng. Ngược lại, một sản phẩm được người dùng thích nhưng tốn chi phí phục vụ vượt khả năng duy trì cũng cần thay đổi cách cung cấp hoặc mô hình thu giá trị.

Với sản phẩm nội bộ, không nhất thiết có khoản thu trực tiếp. Giá trị cho tổ chức có thể là giảm sai sót, giảm thời gian xử lý hoặc tăng năng lực phục vụ. Khi đó vẫn cần xác định người hưởng lợi, chi phí và cách kiểm chứng, thay vì xem việc nội bộ là lý do để không đo hiệu quả.

## 5. Phân biệt đầu ra, kết quả sử dụng và tác động

Ba lớp này giúp nối quản lý dự án với quản lý sản phẩm và vận hành dịch vụ.

| Lớp | Ý nghĩa | Ví dụ |
|---|---|---|
| Đầu ra (output) | Thứ nhóm tạo ra hoặc bàn giao | Chức năng nhắc lịch; hướng dẫn cấu hình; quy trình xác nhận |
| Kết quả sử dụng (outcome) | Thay đổi trong hành vi hoặc tình trạng của người dùng | Khách xác nhận sớm hơn; lễ tân ít phải gọi nhắc; ít khách không đến |
| Tác động (impact) | Hệ quả ở cấp mục tiêu rộng hơn | Năng lực phục vụ được sử dụng tốt hơn; sản phẩm được duy trì; chi phí hỗ trợ giảm |

Một chuỗi giả thuyết có thể là:

```mermaid
flowchart TD
    A["Xây và vận hành khả năng nhắc lịch"] -->|"Dữ liệu liên hệ và thời điểm gửi phù hợp"| B["Khách nhận được và hiểu thông tin"]
    B -->|"Phản hồi hoặc thay đổi lịch thuận tiện"| C["Khách xác nhận hoặc báo hủy sớm hơn"]
    C --> D{"Tiệm sử dụng được giờ giải phóng?"}
    D -->|"Có"| E["Giảm giờ trống không dự kiến"]
    D -->|"Chưa"| F["Điều chỉnh quy trình tiếp nhận lịch thay thế"]
    F --> D
    E -->|"Lợi ích vượt chi phí cung cấp và sử dụng"| G["Giá trị có thể được duy trì"]
```

Mỗi mũi tên là một điều cần kiểm chứng. Nhóm có thể xây đúng chức năng nhưng một mắt xích khác vẫn không hoạt động. Ví dụ, khách báo hủy sớm nhưng tiệm chưa có cách nhận lịch thay thế. Khi đó không nên mặc định rằng chỉ cần gửi thêm thông báo là sẽ cải thiện mục tiêu cuối.

### Ví dụ số liệu giả định

Giả sử có hai giai đoạn quan sát, mỗi giai đoạn có đúng 100 lịch hẹn đủ điều kiện được tính. Quy ước trước khi đo: một lịch bị tính là “khách không đến” khi khách không sử dụng dịch vụ và không báo hủy trước thời hạn mà nhóm đã chọn thống nhất.

| Chỉ số | Trước thay đổi | Sau thay đổi |
|---|---:|---:|
| Lịch hẹn đủ điều kiện | 100 | 100 |
| Lịch khách không đến | 18 | 12 |
| Tỷ lệ khách không đến | 18% | 12% |

Tỷ lệ giảm **6 điểm phần trăm**. Mức giảm tương đối là `(18% - 12%) / 18% ≈ 33,3%`. Hai cách nói này không thay thế cho nhau.

Chưa thể kết luận toàn bộ mức giảm là do chức năng nhắc lịch. Hai giai đoạn có thể khác nhau về khách, nhân sự, thời tiết hoặc cách ghi nhận. Trước khi mở rộng, cần xem cách so sánh có đủ đáng tin cậy không, đồng thời kiểm tra chi phí gửi thông báo, công việc phát sinh và phản hồi của khách. Đây là ví dụ học tập, không phải dữ liệu thị trường hoặc bằng chứng hiệu quả của một sản phẩm thật.

## 6. Khác nhau về cách tổ chức công việc để tạo giá trị

### 6.1. Với sản phẩm: duy trì vòng học hỏi và cung cấp

Nhóm sản phẩm cần liên tục nối bốn việc:

1. **Hiểu vấn đề:** Ai đang gặp trở ngại, cách hiện tại có hạn chế gì?
2. **Kiểm chứng hướng giải quyết:** Điều gì khiến nhóm tin giải pháp sẽ được dùng và có thể duy trì?
3. **Cung cấp khả năng hoạt động được:** Thiết kế, phát triển, thử nghiệm, ra mắt và hỗ trợ.
4. **Học từ sử dụng thực tế:** Đo kết quả, tìm nguyên nhân, quyết định cải tiến, giữ nguyên hoặc dừng.

Không phải mọi vòng đều cần xây tính năng mới. Phỏng vấn, quan sát công việc, thử một quy trình thủ công hoặc phân tích phản hồi có thể giúp giảm bất định trước khi đầu tư lớn. Tuy nhiên, ý kiến tích cực về một ý tưởng chưa đồng nghĩa với việc người dùng sẽ thực sự sử dụng hoặc trả tiền.

Trong ví dụ lịch hẹn, nhóm có thể phát hiện rằng vấn đề chính là lịch làm việc không được cập nhật. Nếu dữ liệu giờ trống sai, một giao diện đặt lịch đẹp hơn có thể khiến nhiều người gặp lịch sai nhanh hơn.

### 6.2. Với dịch vụ: quản lý lời hứa trong từng lần cung cấp

Dịch vụ cần phối hợp:

- **Năng lực phục vụ:** Có đủ người, thời gian, công cụ và quyền xử lý không?
- **Quy trình:** Ai tiếp nhận, ai xác nhận, ai thực hiện, chuyển giao ra sao?
- **Chất lượng:** Điều gì được xem là đúng hẹn, đúng nhu cầu và đủ tốt?
- **Ngoại lệ:** Nếu nhân viên nghỉ, lịch sai hoặc khách đến muộn thì xử lý thế nào?
- **Phục hồi:** Khi không giữ được lời hứa, ai thông báo và hỗ trợ người bị ảnh hưởng?

Tăng số người đặt lịch chưa chắc làm dịch vụ tốt hơn. Nếu tiệm không tăng hoặc phân bổ lại năng lực phục vụ, thời gian chờ có thể tăng. Vì vậy, khi sản phẩm số hỗ trợ một dịch vụ ngoài đời, nhóm phải hiểu giới hạn của hệ thống phục vụ phía sau.

### 6.3. Với dự án: biến thay đổi mong muốn thành kết quả có thể bàn giao

Dự án cần làm rõ:

- Mục tiêu và lý do thực hiện.
- Phạm vi được làm và phần chưa làm.
- Ràng buộc, phụ thuộc và rủi ro.
- Điều kiện nghiệm thu.
- Người nhận bàn giao và cách vận hành tiếp.
- Cách theo dõi lợi ích sau khi dự án kết thúc.

Một dự án chuyển dữ liệu lịch hẹn có thể đặt tiêu chí nghiệm thu về số bản ghi, tính chính xác và khả năng truy cập. Tuy nhiên, để thay đổi có ích, cần thêm đào tạo, hỗ trợ chuyển đổi và người chịu trách nhiệm xử lý lỗi trong giai đoạn sử dụng đầu tiên.

Việc quản lý dự án tốt giúp kiểm soát thay đổi và phối hợp nguồn lực. Tư duy sản phẩm giúp kiểm tra liệu thay đổi đó có đáng làm và có tiếp tục tạo giá trị hay không. Hai năng lực bổ sung cho nhau.

## 7. Cách lựa chọn thước đo phù hợp

Một bộ thước đo cần bám vào lời hứa và rủi ro cụ thể. Không dùng cùng một chỉ số để đại diện cho mọi mặt thành công.

| Góc quản lý | Câu hỏi | Ví dụ thước đo phù hợp trong tình huống |
|---|---|---|
| Sản phẩm | Người dùng có đạt kết quả và tiếp tục nhận giá trị không? | Tỷ lệ tiệm thực sự quản lý lịch trên công cụ; tỷ lệ đặt lịch thành công; mức tiếp tục sử dụng của nhóm tiệm đã bắt đầu |
| Dịch vụ | Lời hứa phục vụ có được thực hiện nhất quán không? | Tỷ lệ lịch được phục vụ đúng giờ theo định nghĩa đã thống nhất; thời gian xử lý yêu cầu đổi lịch; số trường hợp phải làm lại |
| Dự án | Kết quả thay đổi có được hoàn thành, nghiệm thu và bàn giao đúng cam kết không? | Mốc bàn giao đạt; chênh lệch ngân sách; lỗi nghiêm trọng còn mở; mức sẵn sàng của bên tiếp nhận |
| Khả năng duy trì | Giá trị có thể tiếp tục được cung cấp không? | Chi phí vận hành và hỗ trợ; nguồn lực cần cho mỗi tiệm; nguồn thu hoặc lợi ích nội bộ có liên quan |

Một vài lưu ý khi dùng số liệu:

- Số lượt tải hoặc số tài khoản đăng ký chỉ cho biết một phần hành trình. Cần biết người dùng có hoàn thành việc quan trọng không.
- “Đúng hạn” có ý nghĩa với dự án, nhưng không thay thế được bằng chứng rằng giải pháp có ích.
- Chỉ tiêu trung bình có thể che các trường hợp phục vụ rất kém. Khi cần, xem phân bố và phân nhóm theo hoàn cảnh.
- Xác định mẫu số, cửa sổ thời gian và đối tượng đủ điều kiện trước khi so sánh tỷ lệ.
- Theo dõi chỉ số bảo vệ: không giảm công việc gọi điện bằng cách làm tăng lịch sai hoặc số khách bị bỏ sót.
- Thay đổi đồng thời nhiều yếu tố làm việc giải thích kết quả khó hơn. Không gán quan hệ nhân quả chỉ vì hai chỉ số cùng biến động.

## 8. Ranh giới sản phẩm và cách phân công trách nhiệm

### 8.1. Ranh giới cần đủ rõ để ra quyết định

Nếu gọi toàn bộ công ty là “một sản phẩm”, nhóm có thể khó biết mình phải cải thiện điều gì. Nếu gọi mỗi nút bấm là “một sản phẩm”, nhóm lại dễ tối ưu cục bộ mà bỏ quên hành trình người dùng.

Một ranh giới thực dụng cần chỉ rõ:

1. Người dùng hoặc khách hàng chính.
2. Vấn đề hay công việc được hỗ trợ.
3. Trải nghiệm đầu cuối mà nhóm chịu trách nhiệm.
4. Những phụ thuộc quan trọng nằm ngoài quyền kiểm soát.
5. Người có quyền quyết định ưu tiên và người chịu trách nhiệm vận hành.

Với công cụ lịch hẹn, nhóm có thể chịu trách nhiệm từ lúc công bố giờ còn trống tới lúc thông tin đặt hẹn được chuyển chính xác cho tiệm. Nhóm không trực tiếp cắt tóc, nhưng vẫn phải xem chất lượng dịch vụ của tiệm là một phụ thuộc ảnh hưởng đến trải nghiệm khách hàng.

### 8.2. Vai trò không đồng nghĩa với toàn bộ trách nhiệm

Trong thực tế, một người có thể kiêm nhiều vai trò, hoặc nhiều người cùng chia sẻ một nhóm trách nhiệm:

- **Quản lý sản phẩm** làm rõ người dùng, vấn đề, mục tiêu, ưu tiên và bằng chứng để điều chỉnh hướng đi.
- **Quản lý dự án** phối hợp việc thực hiện thay đổi trong ràng buộc và bảo đảm bàn giao rõ ràng.
- **Quản lý hoặc vận hành dịch vụ** duy trì khả năng phục vụ, chất lượng và xử lý ngoại lệ.
- **Thiết kế, kỹ thuật, dữ liệu, kinh doanh và hỗ trợ** cùng góp phần hiểu vấn đề và thực hiện giải pháp.

Tên chức danh có thể khác nhau theo tổ chức. Cần xác nhận ai thực hiện và ai quyết định, không suy ra rằng chỉ người mang chức danh “quản lý sản phẩm” mới cần quan tâm tới giá trị người dùng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| 1. “Có ứng dụng nghĩa là đã có sản phẩm tốt” | Đồng nhất giải pháp với giá trị, bỏ qua vấn đề và chi phí sử dụng; có thể xây thêm phần mềm khi điểm nghẽn nằm ở dịch vụ. | Viết lại thành giả thuyết: “Với lễ tân nhận lịch nhiều kênh, lịch tập trung giúp xác nhận mà không đối chiếu nhiều sổ”; quan sát tác vụ thực tế trước khi thêm tính năng. |
| 2. “Dịch vụ luôn làm riêng, sản phẩm luôn giống hệt nhau” | Phân loại theo mức tùy biến thay vì lời hứa và trách nhiệm; nhận quá nhiều yêu cầu riêng làm chi phí phục vụ vượt khả năng duy trì. | Xác định phần chuẩn hóa, cấu hình được và yêu cầu ngoài phạm vi. Ví dụ, gói hỗ trợ cấu hình lịch là sản phẩm dịch vụ; báo riêng chi phí nhập dữ liệu đặc thù thay vì hứa đáp ứng mọi yêu cầu. |
| 3. “Dự án xong thì công việc sản phẩm cũng xong” | Không phân công trách nhiệm vòng đời; sau ra mắt không ai hỗ trợ, theo dõi lỗi hay kiểm chứng lợi ích. | Chỉ kết thúc dự án khi đã có người nhận vận hành, hướng dẫn, nguồn lực và cách chuyển xử lý sự cố; đặt lịch rà soát kết quả sử dụng sau bàn giao. |
| 4. “Tư duy sản phẩm nghĩa là không có thời hạn hoặc cam kết” | Hiểu học hỏi là không cần ràng buộc, khiến bên liên quan không thể phối hợp. | Giữ mốc và giới hạn nguồn lực, công khai giả định và phần có thể đổi. Ví dụ, giữ ngày thử nghiệm nhưng bỏ tùy biến giao diện để ưu tiên xác nhận lịch chính xác. |
| 5. “Tăng chỉ số của một bên là đủ” | Tối ưu cục bộ chuyển gánh nặng sang người khác; lễ tân bớt nhập liệu nhưng khách phải điền quá nhiều thông tin và bỏ dở. | Đo cả tỷ lệ hoàn tất đặt lịch và công việc của lễ tân; thử bỏ trường không cần thiết, chỉ chấp nhận cải tiến khi chỉ số bảo vệ không xấu đi. |
| 6. “Cứ đúng kế hoạch là tạo ra giá trị” | Dùng bằng chứng thực thi thay cho bằng chứng nhu cầu và sử dụng; bàn giao đủ màn hình nhưng không ai đạt kết quả tốt hơn. | Tách nghiệm thu đầu ra khỏi đánh giá kết quả: “chức năng xin nghỉ hoạt động” phải đi kèm đo “yêu cầu hợp lệ hoàn tất mà không gọi bổ sung” trên nhóm và thời gian đã định nghĩa. |

## 9. Mẫu phân tích một đề xuất trước khi lập kế hoạch

Dùng mẫu ngắn sau khi gặp một ý tưởng mới:

```text
Đối tượng sử dụng:
Người chọn mua hoặc cấp nguồn lực:
Hoàn cảnh và vấn đề:
Cách họ đang giải quyết:
Kết quả mong muốn:
Giải pháp hoặc lời hứa dự kiến:
Phần được quản lý như sản phẩm:
Hoạt động dịch vụ cần có:
Thay đổi cần tổ chức thành dự án:
Giả định chưa được kiểm chứng:
Dấu hiệu cho thấy kết quả tốt hơn:
Chi phí, giới hạn và chỉ số cần bảo vệ:
Người chịu trách nhiệm sau bàn giao:
```

## Sản phẩm mẫu: Bản thiết kế giá trị cho lịch hẹn tiệm An

### Bối cảnh và dữ kiện đầu vào

Đây là tình huống giả định, không phải dữ liệu của một tiệm thật. Tiệm An có hai thợ và một lễ tân; mỗi lịch cắt tóc cần một thợ trong 30 phút. Lễ tân hiện nhận lịch qua tin nhắn và sổ giấy nên phải đối chiếu trước khi xác nhận. Khách muốn biết chắc giờ được phục vụ, chủ tiệm cấp nguồn lực triển khai, còn lễ tân là người vận hành trực tiếp.

Nhóm dành hai tuần cho dự án thiết lập, kiểm thử và bàn giao công cụ, sau đó quan sát hai tuần sử dụng thực tế. Phạm vi chỉ hỗ trợ đặt và hủy lịch cắt tóc, chưa làm thanh toán hay chương trình thành viên. Mọi lịch đã nhận qua điện thoại hoặc tin nhắn cũng phải được lễ tân cập nhật vào cùng lịch làm việc trước khi tiếp tục nhận đặt chỗ. Khi chưa bảo đảm dữ liệu này, tiệm tạm dừng nhận lịch mới trên công cụ thay vì công bố giờ trống sai.

### Đầu ra hoàn chỉnh: Bản thống nhất phạm vi, quy tắc và trách nhiệm

| Thành phần | Nội dung đã điền cho tình huống |
|---|---|
| Giả thuyết giá trị | Với khách muốn đặt trước và lễ tân nhận lịch nhiều kênh, một lịch làm việc thống nhất giúp khách có xác nhận rõ ràng và lễ tân không phải đối chiếu nhiều sổ. Phải kiểm chứng bằng sử dụng, chưa coi là lợi ích đã đạt. |
| Ranh giới sản phẩm | Công bố giờ trống, nhận yêu cầu, kiểm tra năng lực, xác nhận hoặc từ chối, hủy và cập nhật giờ trống; không bao gồm thực hiện cắt tóc. |
| Lời hứa dịch vụ | Tiệm bố trí thợ theo lịch đã xác nhận; lễ tân tiếp nhận sai lệch, liên hệ khách và thống nhất phương án thay thế khi không thể phục vụ. |
| Dự án thay đổi | Thiết lập công cụ, nhập lịch hiện có, tập huấn lễ tân, chạy thử và bàn giao trong hai tuần. Chủ tiệm nghiệm thu; thời hạn không tự thay thế điều kiện chất lượng. |
| Trách nhiệm sau bàn giao | Người phụ trách sản phẩm theo dõi giá trị và ưu tiên cải tiến; lễ tân cập nhật lịch và xử lý từng yêu cầu; chủ tiệm quyết định năng lực và cách phục hồi dịch vụ; đầu mối kỹ thuật nhận lỗi công cụ. |
| Điều kiện kết thúc dự án | Các quy tắc R1–R5 dưới đây được kiểm thử đạt, lịch hiện có được đối chiếu, không còn lỗi xác nhận trùng đang mở, lễ tân thao tác được và chủ tiệm ký nhận trách nhiệm vận hành. Nếu chưa đạt thì sửa hoặc hoãn bàn giao, không mặc định đóng dự án theo lịch. |
| Đo sau bàn giao | Trong hai tuần sử dụng đầu sau nghiệm thu, tính số yêu cầu hợp lệ được xác nhận mà không cần gọi bổ sung / tổng yêu cầu hợp lệ. Hợp lệ là yêu cầu có đủ thông tin bắt buộc và chọn giờ làm việc được công bố; giữ cả yêu cầu bị từ chối do hết chỗ trong mẫu số, loại bản ghi thử và bản ghi gửi lặp của cùng yêu cầu. Báo cả tử số, mẫu số và số bị loại để không che thất bại. |
| Chỉ số bảo vệ và quyết định | Ghi số lịch xác nhận trùng, phút xử lý của lễ tân và phản hồi khách. Nếu có lịch trùng do công cụ thì dừng nhận lịch mới trên công cụ, xử lý lịch đã xác nhận và sửa trước khi mở lại. Nếu tác vụ không thuận lợi hơn hoặc công việc lễ tân tăng, tìm điểm nghẽn trước khi mở rộng, không coi ngày ra mắt là bằng chứng thành công. |

Các quy tắc dưới đây là tiêu chí chấp nhận dạng **Given–When–Then**: điều kiện ban đầu, sự kiện, kết quả có thể kiểm tra.

| Mã | Given: Điều kiện ban đầu | When: Sự kiện | Then: Kết quả phải đạt |
|---|---|---|---|
| R1 | Lịch làm việc đã cập nhật; một thợ còn đủ 30 phút liên tục | Khách gửi yêu cầu hợp lệ cho khung giờ đó | Chỉ ghi trạng thái xác nhận khi chỗ đã được ghi nhận vào lịch; khách và lễ tân cùng thấy mã lịch, giờ và trạng thái thống nhất. |
| R2 | Chỉ còn một chỗ khả dụng trong khung giờ | Hai khách cùng yêu cầu chỗ cuối | Tối đa một yêu cầu được xác nhận; khách còn lại nhận thông báo hết chỗ và được chọn giờ khác, không nhận lời hứa phục vụ sai. |
| R3 | Khách có lịch xác nhận còn hiệu lực | Khách hủy lịch thành công | Lịch chuyển sang đã hủy, lễ tân thấy thay đổi và năng lực được cập nhật trước khi nhận yêu cầu tiếp theo; gửi lại cùng yêu cầu hủy không giải phóng chỗ hai lần. |
| R4 | Một thợ nghỉ đột xuất làm thiếu năng lực cho lịch đã xác nhận | Lễ tân cập nhật sự vắng mặt | Chặn nhận thêm lịch vượt năng lực, hiển thị các lịch bị ảnh hưởng; lễ tân liên hệ khách để thống nhất đổi giờ hoặc hủy, không âm thầm sửa giờ đã hứa. |
| R5 | Công cụ không xác định được yêu cầu vừa gửi đã được ghi nhận hay chưa | Khách chưa nhận được phản hồi chắc chắn | Không thông báo xác nhận giả; cho tra cứu trạng thái theo cùng mã yêu cầu, hướng dẫn liên hệ lễ tân nếu cần. Lễ tân đối chiếu trước khi nhận lại để tránh tạo lịch trùng. |

**Luồng đầu-cuối:** Lễ tân cập nhật năng lực → khách chọn giờ → công cụ kiểm tra và ghi nhận → hai bên nhận cùng xác nhận → tiệm thực hiện dịch vụ hoặc xử lý ngoại lệ → người phụ trách sản phẩm rà số liệu và quyết định bước tiếp theo. Dự án có thể kết thúc sau nghiệm thu; hai trách nhiệm cung cấp dịch vụ và quản lý sản phẩm vẫn tiếp tục.

### Phân tích lựa chọn thiết kế và ngoại lệ

1. **Dùng một lịch thống nhất thay vì chỉ thêm giao diện.** Nếu vẫn nhận lịch ngoài mà không cập nhật, nhóm chỉ chuyển lỗi đối chiếu sang khách. Quy tắc dừng nhận khi dữ liệu chưa đáng tin bảo vệ lời hứa giá trị.
2. **Tách xác nhận yêu cầu khỏi việc đã gửi yêu cầu.** Khách cần một chỗ phục vụ thật, không chỉ một thông báo đẹp; R1, R2 và R5 làm rõ điều kiện để có lời hứa chắc chắn, kể cả lúc tranh chỗ hoặc lỗi phản hồi.
3. **Tách nghiệm thu dự án khỏi bằng chứng giá trị.** Kiểm thử R1–R5 cho biết đầu ra sẵn sàng sử dụng, còn thước đo sau bàn giao cho biết khách và lễ tân có thực sự thuận lợi hơn không; không gộp hai kết luận.
4. **Giữ trách nhiệm phục hồi ở dịch vụ.** Trường hợp thợ nghỉ tại R4 không được giải quyết chỉ bằng sửa dữ liệu. Chủ tiệm và lễ tân phải phối hợp với khách; hệ thống hỗ trợ phát hiện và chặn nhận quá tải chứ không tự quyết thay khách.

## Bài thực hành

Các dữ kiện dưới đây là tình huống học tập giả định, độc lập giữa các bài. Viết câu trả lời trước khi mở phần đáp án.

### Bài 1: Phân biệt lớp trách nhiệm

Một trung tâm ngoại ngữ muốn có cổng học viên để xem lịch, xin nghỉ và nhận thông báo. Trung tâm dự định triển khai trong một học kỳ. Giáo vụ vẫn cần xử lý các yêu cầu đổi lớp và hỗ trợ học viên gặp lỗi.

Hãy xác định:

1. Phần nào có thể được quản lý như một sản phẩm?
2. Những hoạt động nào mang tính dịch vụ?
3. Dự án triển khai nên kết thúc theo điều kiện nào?
4. Ai cần chịu trách nhiệm sau khi kết thúc dự án?
5. Một chỉ số đầu ra và một chỉ số kết quả sử dụng phù hợp là gì?

### Bài 2: Đánh giá một phát biểu thành công

Một trung tâm ngoại ngữ triển khai cổng học viên có chức năng xem lịch và xin nghỉ để giảm việc trao đổi nhiều kênh. Nhóm báo cáo: “Đã hoàn thành đủ 12 màn hình đúng hạn nên cổng học viên đã thành công.” Chưa có dữ liệu về tác vụ hay công việc giáo vụ sau ra mắt.

Hãy chỉ ra điều gì đã được chứng minh, điều gì chưa được chứng minh và hai thông tin cần tìm thêm trước khi đánh giá giá trị. Đầu ra là một nhận xét tối đa 150 từ, kèm định nghĩa cách đo hai thông tin đó; không coi phát biểu báo cáo là bằng chứng đã kiểm tra độc lập.

### Bài 3: Tính kết quả mà không suy diễn nhân quả

Một dịch vụ đặt lịch thử thay đổi cách nhắc hẹn. Trước thay đổi có 200 lịch đủ điều kiện, 30 lịch khách không đến; sau thay đổi có 160 lịch đủ điều kiện, 16 lịch khách không đến. Hai giai đoạn đều dài hai tuần và dùng cùng định nghĩa: khách không sử dụng dịch vụ, không báo hủy trước thời hạn đã thống nhất. Chưa kiểm soát cơ cấu khách và nhân sự.

Hãy tính tỷ lệ mỗi giai đoạn, mức giảm theo điểm phần trăm và mức giảm tương đối. Viết một kết luận không khẳng định nhân quả; đề xuất một chỉ số bảo vệ và một thông tin cần kiểm tra trước khi mở rộng. Đầu ra gồm phép tính và một đoạn khuyến nghị ngắn.

### Bài 4: Tìm chỗ đứt trong chuỗi giá trị

Một trung tâm ngoại ngữ đã mở cổng học viên cho phép xin nghỉ, nhưng giáo vụ vẫn yêu cầu học viên gọi điện vì chưa có quy trình tiếp nhận yêu cầu trực tuyến. Học viên phải làm cả hai việc.

Hãy xác định vấn đề nằm ở lớp nào và đề xuất một bước kiểm chứng nhỏ trước khi yêu cầu nhóm xây thêm tính năng. Đầu ra gồm giả thuyết điểm nghẽn, người nhận xử lý, cách kiểm chứng và điều kiện dừng thử nếu học viên bị bỏ sót.

### Bài 5: Thiết kế bàn giao và trách nhiệm vòng đời

Một thư viện có một thủ thư trực mỗi ca, hiện nhận yêu cầu giữ sách qua điện thoại. Nhóm dự kiến thử biểu mẫu giữ sách trong hai tuần; mỗi cuốn chỉ có một bản và vẫn cho mượn tại quầy. Thủ thư chỉ chắc chắn sách còn khi đã đối chiếu và đặt riêng bản sách. Mục tiêu là giúp bạn đọc biết yêu cầu đã được xác nhận trước khi đến; chưa có dữ liệu chứng minh biểu mẫu sẽ giảm công việc.

Soạn bản thiết kế tối đa một trang: giả thuyết giá trị, ranh giới sản phẩm, hoạt động dịch vụ, phạm vi dự án, người nhận vận hành, ít nhất ba tiêu chí Given–When–Then gồm trường hợp sách vừa được mượn tại quầy, một thước đo kết quả và một chỉ số bảo vệ. Chỉ rõ điều kiện kết thúc dự án mà không tuyên bố trước lợi ích sẽ đạt.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–5 sau khi tự giải</summary>

**Bài 1:** Cổng học viên có thể là sản phẩm nội bộ phục vụ học viên và giáo vụ nếu có mục tiêu, phạm vi và trách nhiệm vòng đời rõ ràng. Tiếp nhận đổi lớp, hỗ trợ sử dụng và xử lý ngoại lệ là các hoạt động dịch vụ. Dự án triển khai có thể kết thúc khi hệ thống được nghiệm thu, người vận hành sẵn sàng, dữ liệu và quy trình được bàn giao theo tiêu chí đã thống nhất. Sau đó vẫn cần chủ sở hữu sản phẩm và người vận hành. “Hoàn thành chức năng xin nghỉ” là đầu ra; “học viên gửi được yêu cầu hợp lệ mà không phải gọi bổ sung” là một kết quả sử dụng có thể đo. Phân biệt như vậy vì bàn giao công cụ không thay thế việc xử lý yêu cầu mỗi ngày hay trách nhiệm cải tiến lâu dài.

**Bài 2:** Nếu báo cáo chính xác, nó cho thấy 12 màn hình được giao đúng mốc, chưa cho thấy học viên sử dụng được, giáo vụ giảm việc hay trung tâm duy trì được giải pháp. Cần kiểm tra: (1) tỷ lệ yêu cầu xin nghỉ hợp lệ hoàn tất / tổng yêu cầu hợp lệ trong hai tuần đầu; (2) số yêu cầu vẫn phải gọi hoặc nhắn bổ sung / tổng yêu cầu hợp lệ cùng thời gian. Loại bản ghi thử, giữ cả yêu cầu thất bại, báo số lượng cùng tỷ lệ. Hai thước đo kiểm tra kết quả và việc phải dùng nhiều kênh; số màn hình chỉ mô tả đầu ra.

**Bài 3:** Trước: `30 / 200 = 15%`; sau: `16 / 160 = 10%`. Giảm `15% - 10% = 5 điểm phần trăm`; giảm tương đối `(15% - 10%) / 15% ≈ 33,3%`. Có cải thiện quan sát được, chưa thể quy toàn bộ cho cách nhắc hẹn vì thành phần khách và nhân sự chưa được kiểm soát. Kiểm tra chi phí hoặc thời gian gọi bổ sung trên mỗi lịch đủ điều kiện làm chỉ số bảo vệ; đối chiếu phân nhóm khách đặt mới và khách quay lại giữa hai giai đoạn trước khi cân nhắc mở rộng. Không dùng việc số ca giảm từ 30 xuống 16 để đại diện cho tỷ lệ vì mẫu số khác nhau.

**Bài 4:** Giả thuyết là đứt gãy giữa khả năng sản phẩm và quy trình dịch vụ: giáo vụ chưa tiếp nhận trực tuyến nên học viên phải làm hai lần. Thử với một lớp trong một tuần, cử một người giáo vụ theo dõi hộp yêu cầu và một người dự phòng, công bố thời gian xác nhận không quá một ngày làm việc. Đối chiếu hằng ngày yêu cầu gửi và xác nhận; đo số yêu cầu hợp lệ hoàn tất không cần gọi / tổng yêu cầu hợp lệ của lớp. Nếu có yêu cầu quá hạn hoặc bị bỏ sót, dừng đưa thêm học viên vào thử, chủ động xử lý yêu cầu đang chờ và dùng kênh hỗ trợ cũ. Đây là thử nghiệm quy trình phối hợp vì chưa có bằng chứng rằng cần thêm màn hình.

**Bài 5:** Một bản thiết kế phù hợp có thể gồm:

- **Giả thuyết và ranh giới:** Với bạn đọc muốn đến lấy sách, biểu mẫu gửi yêu cầu và phản hồi trạng thái giúp tránh chuyến đi khi sách không còn; sản phẩm bao gồm tiếp nhận, tra trạng thái và thông báo, không bao gồm toàn bộ nghiệp vụ mượn trả.
- **Dịch vụ và trách nhiệm:** Thủ thư đối chiếu tồn thực, đặt riêng sách và xác nhận hoặc từ chối, có người nhận bàn giao giữa ca. Người phụ trách sản phẩm theo dõi hiệu quả; quản lý thư viện quyết định ưu tiên và năng lực phục vụ.
- **Dự án:** Thiết lập biểu mẫu, hướng dẫn thủ thư, kiểm thử trạng thái và bàn giao trong hai tuần. Kết thúc khi các tiêu chí sau đạt, có đầu mối vận hành và xử lý sự cố, không còn lỗi xác nhận sai đang mở; nếu chưa đạt thì hoãn bàn giao hoặc thu hẹp phạm vi.
- **Tiêu chí 1:** Given yêu cầu đủ thông tin, When bạn đọc gửi, Then nhận mã tra cứu với trạng thái chờ, chưa được hứa sách đã sẵn sàng. Vì gửi yêu cầu không đồng nghĩa tồn kho đã được kiểm tra.
- **Tiêu chí 2:** Given bản sách đã được thủ thư đối chiếu và đặt riêng, When thủ thư xác nhận, Then bạn đọc thấy đã sẵn sàng để lấy; không xác nhận thêm yêu cầu khác cho cùng bản sách. Vì chỉ có một bản, năng lực phục vụ phải đi cùng lời hứa.
- **Tiêu chí 3:** Given bản sách vừa được mượn tại quầy trước khi giữ riêng, When thủ thư xử lý yêu cầu trực tuyến, Then từ chối rõ lý do hoặc đề nghị chờ có sự đồng ý, không báo sẵn sàng. Đây là nhánh biên do kênh tại quầy cùng dùng một nguồn sách.
- **Đo lường:** Trong hai tuần sau bàn giao, đo yêu cầu hợp lệ được thông báo kết quả trước lúc bạn đọc đến / tổng yêu cầu hợp lệ; ghi cả thời điểm phản hồi và việc đến nhận theo quy ước, không tự suy từ việc đã gửi thông báo. Bảo vệ bằng số lần báo sẵn sàng nhưng không có sách, mục tiêu bằng không; nếu xảy ra thì xử lý trường hợp bị ảnh hưởng và sửa quy trình trước khi mở rộng. Đây là kế hoạch kiểm chứng, không phải kết quả đã đạt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một gói hỗ trợ kỹ thuật được chuẩn hóa có thể vừa là dịch vụ vừa được quản lý như sản phẩm?
2. Một dự án có thể tác động tới nhiều sản phẩm không? Điều này nói gì về cách phân loại ba khái niệm?
3. Khác nhau giữa đầu ra, kết quả sử dụng và tác động là gì? Vì sao không thể dùng số tính năng làm đại diện cho cả ba?
4. Nếu người chọn mua không phải người trực tiếp sử dụng, chỉ phỏng vấn người mua có thể bỏ sót điều gì?
5. Vì sao điểm bàn giao dự án không phải điểm kết thúc trách nhiệm tạo giá trị? Cần làm rõ ai trước khi đóng dự án?
6. Nếu công việc lễ tân giảm nhưng khách bỏ dở đặt lịch nhiều hơn, có thể kết luận giá trị đã tăng không? Cần kiểm tra gì?

<details>
<summary>Mở đáp án Câu hỏi 1–6 sau khi tự trả lời</summary>

1. Dịch vụ mô tả quá trình phục vụ, còn quản lý sản phẩm chú ý nhóm người dùng, lời hứa, phạm vi và vòng đời. Một gói hỗ trợ có thể được chuẩn hóa và cải tiến qua nhiều chu kỳ nên hai góc nhìn cùng hữu ích, không loại trừ nhau.
2. Có, chẳng hạn dự án chuyển một nền tảng thanh toán dùng chung có thể ảnh hưởng nhiều sản phẩm. Dự án phân loại cách tổ chức thay đổi có điều kiện kết thúc, không phải một loại giải pháp đối lập với sản phẩm hoặc dịch vụ.
3. Đầu ra là thứ đã tạo; kết quả sử dụng là thay đổi của người dùng; tác động là hệ quả đối với mục tiêu rộng hơn. Nhiều tính năng không bảo đảm được dùng hay cải thiện mục tiêu, vì mỗi mũi tên còn có giả định cần kiểm chứng.
4. Có thể bỏ sót thao tác và chi phí chuyển đổi của người dùng trực tiếp. Chủ tiệm muốn báo cáo đẹp nhưng lễ tân phải nhập hai lần thì giải pháp vẫn khó được dùng đều; phải quan sát cả hành trình và các vai trò chịu ảnh hưởng.
5. Sau bàn giao vẫn có lỗi, hỗ trợ, thay đổi nhu cầu và nhu cầu kiểm chứng lợi ích. Phải xác định người nhận vận hành, đầu mối xử lý sự cố và người chịu trách nhiệm giá trị, kèm quyền quyết định và nguồn lực; chức danh đơn thuần chưa đủ.
6. Chưa thể kết luận vì có thể chỉ chuyển gánh nặng sang khách. Đối chiếu tỷ lệ hoàn tất, lý do bỏ dở, nhóm khách chịu tác động và chi phí phục vụ tổng thể trong cùng kỳ; chỉ số của lễ tân phải được đọc cùng chỉ số bảo vệ trải nghiệm khách.

</details>

## Checklist nghiệm thu

- [ ] Mô tả được người dùng trực tiếp, người chọn mua và người cấp nguồn lực, không mặc định họ là một người.
- [ ] Giả thuyết giá trị ghi rõ hoàn cảnh, kết quả mong muốn và cách hiện tại để so sánh, không chỉ liệt kê tính năng.
- [ ] Ranh giới sản phẩm bao quát hành trình có kết quả, nêu rõ phần ngoài phạm vi và phụ thuộc vào dịch vụ.
- [ ] Tách rõ thay đổi có điều kiện kết thúc của dự án với công việc phục vụ và cải tiến còn tiếp tục.
- [ ] Quy tắc xác nhận chỉ hứa kết quả khi có năng lực đáp ứng, có tiêu chí kiểm tra lúc hai yêu cầu tranh cùng nguồn lực.
- [ ] Có người nhận xử lý ngoại lệ, phương án khôi phục và cách thông báo khi không giữ được lời hứa với khách.
- [ ] Điều kiện kết thúc dự án bao gồm nghiệm thu, dữ liệu, hướng dẫn và người nhận vận hành, không chỉ một ngày trên kế hoạch.
- [ ] Thước đo phân biệt đầu ra, kết quả và tác động; tỷ lệ ghi tử số, mẫu số, đối tượng đủ điều kiện và cửa sổ thời gian.
- [ ] Ít nhất một chỉ số bảo vệ kiểm tra việc chuyển gánh nặng hoặc tạo rủi ro cho nhóm khác, kèm điều kiện dừng hoặc sửa.
- [ ] Kế hoạch học sau bàn giao có đầu mối rà soát, bằng chứng cần thu và cách quyết định cải tiến, giữ nguyên hay dừng; không suy nhân quả từ so sánh trước–sau đơn thuần.

## Kết luận

Sản phẩm tập trung vào giải pháp và giá trị được duy trì cho một nhóm người dùng. Dịch vụ tập trung vào cách lời hứa được thực hiện qua hoạt động phục vụ. Dự án tập trung vào việc tổ chức một thay đổi có điều kiện kết thúc. Một hệ thống thực tế thường cần cả ba góc nhìn.

Khi nhận một yêu cầu mới, hãy hỏi theo thứ tự: **ai đang cần kết quả gì, giải pháp và dịch vụ nào cùng tạo ra kết quả đó, thay đổi nào cần thực hiện, rồi ai sẽ duy trì và kiểm chứng giá trị sau bàn giao**. Cách đặt câu hỏi này giúp ưu tiên và lập lộ trình dựa trên vấn đề, thay vì chỉ quản lý danh sách việc phải xây.

## Tài liệu tham khảo

- [The Scrum Guide — hướng dẫn Scrum chính thức](https://scrumguides.org/scrum-guide.html): Tra phần định nghĩa sản phẩm, Product Owner và Product Goal để đối chiếu ranh giới sản phẩm, trách nhiệm tối đa hóa giá trị và định hướng dài hạn. Đây là một khuôn khổ cụ thể, không phải yêu cầu mọi nhóm sản phẩm đều dùng Scrum.
- [Project Management Institute — kiến thức quản lý dự án](https://www.pmi.org/): Tra mục giới thiệu project và project management để đối chiếu tính tạm thời, kết quả riêng biệt, ràng buộc và trách nhiệm bàn giao của dự án; dùng để phân biệt với công việc vận hành thường xuyên.
- [ISO — ISO 9000:2015, Quality management systems — Fundamentals and vocabulary](https://www.iso.org/): Tra tiêu chuẩn theo mã ISO 9000:2015, nhóm thuật ngữ liên quan đến đầu ra, product và service để đối chiếu cách diễn đạt chuẩn về sản phẩm, dịch vụ và chất lượng. Bài học dùng thêm góc nhìn quản lý giá trị, không coi định nghĩa của một chuẩn là toàn bộ thực hành quản lý sản phẩm.
