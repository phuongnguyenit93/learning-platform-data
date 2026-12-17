# Phân biệt sản phẩm, mặt hàng bán được và mã hàng nội bộ

> Trọng tâm là nối đúng thứ khách lựa chọn với thứ cửa hàng cam kết giao, tài nguyên cần giữ và phần tiền được hoàn trên từng dòng đơn. Nguyên tắc cốt lõi: tên sản phẩm dùng để giới thiệu, mặt hàng bán được dùng để xác định lựa chọn mua, còn mã hàng nội bộ phục vụ nhận diện trong một phạm vi vận hành; không dùng một nhãn thay cho cả ba vai trò.

## Mục tiêu học tập

- Phân biệt sản phẩm giới thiệu, mặt hàng khách có thể đặt và đối tượng hàng hóa được quản lý bằng mã nội bộ.
- Xác định quan hệ giữa biến thể, đơn vị bán, gói hàng, chào bán và tài nguyên tồn kho mà không ép mọi quan hệ thành một-một.
- Tính lượng cần giữ và số tiền có thể hoàn khi cùng một mã hàng được bán lẻ hoặc nằm trong gói nhiều đơn vị.
- Viết tiêu chí nghiệm thu cho chọn đúng mặt hàng, tranh đơn vị cuối, gửi lại yêu cầu và trả một phần đơn đã có ưu đãi.

## 1. Ba khái niệm đang giải quyết ba việc khác nhau

Bài học dùng một bộ thuật ngữ nghiệp vụ làm việc. Các nền tảng có thể gọi cùng đối tượng là product, variant, item, SKU hoặc offer theo cách khác nhau. Khi phân tích hệ thống thật, phải ghi rõ ý nghĩa được chọn thay vì suy cấu trúc dữ liệu từ tên tiếng Anh.

| Khái niệm trong bài | Câu hỏi cần trả lời | Ví dụ | Không được suy ra chỉ từ khái niệm đó |
|---|---|---|---|
| **Sản phẩm** | Cửa hàng đang giới thiệu nhóm giá trị hoặc dòng sản phẩm nào? | Dòng Cốc gốm Mây 350 ml, có màu xanh và trắng | Đã chọn màu nào, mua bao nhiêu chiếc, giá chính xác, kho nào giữ hàng |
| **Mặt hàng bán được** | Một đơn vị khách được phép đặt gồm chính xác thứ gì? | Một cốc xanh 350 ml; một gói ba cốc xanh 350 ml | Mỗi mặt hàng luôn có một mã tồn riêng, hoặc chỉ bán tại một giá cho mọi khách |
| **Mã hàng nội bộ** | Cửa hàng hoặc đơn vị vận hành dùng mã nào để nhận diện một đối tượng hàng hóa trong phạm vi của mình? | `COC-X-350` nhận diện cốc xanh 350 ml của cửa hàng | Mã duy nhất trên toàn thị trường, tự chứa giá/ưu đãi, tự chứng minh còn hàng hoặc quyền bán |

Trong các ví dụ, mã hàng nội bộ được gọi ngắn là **SKU nội bộ**, dùng cho đối tượng hàng hóa cần quản lý tồn theo đơn vị cơ sở. Đây là quy ước của cửa hàng mẫu, không phải khẳng định rằng mọi phần mềm đều dùng SKU ở cùng một cấp. Có hệ thống gán SKU cho từng biến thể; có hệ thống gán thêm SKU cho gói đóng sẵn. Điều quan trọng là xác định đối tượng, đơn vị đo và phạm vi mà mã đang nhận diện.

### 1.1. Sản phẩm tổ chức việc khám phá và so sánh

Một trang “Cốc gốm Mây 350 ml” có thể gom nhiều màu, ảnh, mô tả công dụng và khoảng giá. Trang này giúp khách tìm đúng dòng sản phẩm. Tuy nhiên, nút “Thêm vào giỏ” phải dẫn tới một lựa chọn đủ rõ để kiểm tra khả năng bán và thực hiện đơn.

Nếu xanh còn hàng nhưng trắng hết, không được lấy số còn hàng của cả dòng sản phẩm để cam kết giao màu trắng. Nếu trang hiện “từ 100.000 đồng”, chưa thể coi mọi biến thể hoặc mọi gói đều có giá 100.000 đồng. Giá và điều kiện cuối phải gắn với lựa chọn cụ thể mà khách chấp nhận.

Không bắt buộc mọi sản phẩm phải có nhiều mặt hàng. Một sản phẩm chỉ có một lựa chọn vẫn cần làm rõ đơn vị bán và đối tượng thực hiện. Khi bổ sung biến thể sau này, các đơn cũ không được tự chuyển sang một lựa chọn mới chỉ vì cách tổ chức trang đã thay đổi.

### 1.2. Mặt hàng bán được xác định đơn vị giao dịch

Một mặt hàng đủ rõ để mua cần xác định các thuộc tính làm thay đổi thứ phải giao hoặc quyền phải cấp. Với cốc mẫu, đó là dòng sản phẩm, màu, dung tích và quy cách bán. Các lựa chọn phải tương thích: không tạo tổ hợp “màu đỏ, 500 ml” nếu cửa hàng không có hoặc không kinh doanh tổ hợp đó.

“Một” ở dòng giỏ phải có nghĩa thống nhất. Một chiếc, một hộp ba chiếc và một bộ cốc kèm trà là ba đơn vị bán khác nhau. Số lượng `2` của hộp ba chiếc tạo nhu cầu sáu chiếc, không phải hai chiếc. Một ảnh hiển thị ba chiếc không đủ để xác định đơn vị bán nếu nội dung lựa chọn chưa nói rõ.

Khắc tên hoặc gói quà có thể là tùy chọn thêm chứ không nhất thiết là một biến thể tồn mới. Phải quyết định tùy chọn đó có làm thay đổi tài nguyên, giá, điều kiện đổi trả hoặc cách nhận diện dòng hay không. Không mặc định cứ có thêm một lựa chọn giao diện là phải tạo thêm SKU.

### 1.3. Mã nội bộ là phương tiện nhận diện, không thay thế quy tắc

`COC-X-350` có thể gợi người vận hành nhớ màu và dung tích. Nhưng hệ thống không nên chỉ dựa vào cách tách chuỗi mã để biết đơn vị bán, thuế, giá hay quyền được giảm. Các quy tắc này phải có nguồn và hiệu lực riêng; đổi cách đặt mã không được làm một đơn cũ tự đổi cam kết.

Cần phân biệt **định danh ổn định của bản ghi** với **mã nghiệp vụ người dùng nhìn thấy**. Cửa hàng có thể đổi mã hiển thị để chuẩn hóa vận hành nhưng vẫn phải truy lại đúng hàng và các giao dịch trước đó. Nếu mô hình đang dùng mã làm định danh không đổi, quy tắc đổi mã phải giữ liên kết lịch sử hoặc dùng cơ chế ánh xạ được kiểm soát; không ghi đè lịch sử bằng một đối tượng khác.

SKU nội bộ cũng khác mã vạch hoặc mã do nhà cung cấp sử dụng. Một mã quét có thể thuộc chiếc hoặc hộp; mã của đối tác có phạm vi của đối tác. Tra được một chuỗi chưa đủ để kết luận khách đang mua đơn vị nào. Phải xác nhận đúng bản ghi hàng, quy cách và phạm vi của mã trước khi dùng kết quả cho giỏ hay kho.

## 2. Vẽ quan hệ trước khi chọn trường dữ liệu

### 2.1. Quan hệ thường gặp nhưng không phải quy luật cứng

Một dòng sản phẩm có thể có nhiều lựa chọn bán được. Một lựa chọn bán được có thể tiêu thụ một hoặc nhiều tài nguyên. Ngược lại, một tài nguyên có thể được dùng cho nhiều cách bán. Việc dựng thêm bảng hoặc mã chỉ có ý nghĩa khi nó bảo vệ được các quan hệ nghiệp vụ này.

| Quan hệ | Ca mẫu | Quy tắc cần làm rõ |
|---|---|---|
| Một sản phẩm, nhiều mặt hàng | Cốc xanh và cốc trắng | Khách chọn màu nào; từng màu có giá, tồn và khả năng bán riêng ra sao |
| Một mặt hàng, một tài nguyên | Một cốc xanh lấy một chiếc từ `COC-X-350` | Đơn vị tồn cơ sở là chiếc; chọn kho theo quy tắc thực hiện |
| Một mặt hàng, nhiều tài nguyên | Bộ một cốc xanh và một hộp trà | Cần đủ cả hai theo chính sách bộ; xử lý thế nào nếu chỉ giữ được một phần |
| Nhiều mặt hàng, cùng tài nguyên | Cốc xanh bán chiếc và gói ba chiếc ghép khi xử lý đơn | Cùng sử dụng lượng khả dụng của `COC-X-350`; không tạo hai tồn độc lập |
| Một SKU, nhiều vị trí tồn | Cốc xanh ở kho Hà Nội và kho TP.HCM | Mỗi vị trí có số lượng riêng; không giữ một chiếc đồng thời ở hai kho |
| Một mặt hàng, nhiều chào bán | Cùng mặt hàng có điều kiện khác theo kênh hoặc nhà bán | Chốt đúng bên bán, phạm vi giá và điều kiện; không suy từ mặt hàng chung |

**Chào bán** bổ sung câu trả lời “ai bán, trên kênh nào, với điều kiện gì”. Nó được tách ra để không nhét mọi biến động thương mại vào định nghĩa mặt hàng. Trong một cửa hàng một bên bán, phần chào bán có thể được thể hiện đơn giản. Trên sàn, cùng mẫu cốc do hai nhà bán độc lập bán không làm hai bên có chung tồn, cùng giá hoặc cùng trách nhiệm hoàn tiền.

### 2.2. Gói ghép khi bán và gói đóng sẵn là hai mô hình khác nhau

- **Gói ghép khi bán:** một gói ba cốc lấy ba chiếc từ nguồn cốc lẻ theo chính sách. Không có lượng tồn gói độc lập. Tăng giữ một gói phải chiếm ba chiếc đang dùng chung với cách bán lẻ.
- **Gói đóng sẵn được quản lý riêng:** cửa hàng có thể quản lý một hộp nguyên ba cốc như một đối tượng tồn riêng. Khi chuyển cốc lẻ thành hộp, phải ghi nhận chuyển đổi tương ứng; không vừa để nguyên ba chiếc khả dụng vừa cộng thêm một hộp khả dụng để bán hai lần.

Hai mô hình không được áp dụng đồng thời cho cùng lượng hàng mà không có sự kiện chuyển đổi rõ ràng. Bài này dùng **gói ghép khi bán**. Sự phân biệt giúp tính đúng lượng cần giữ, chọn đúng cách xử lý khi thiếu một chiếc và hiểu vì sao không thể nhân số lượng tồn gói một cách tùy ý.

### 2.3. Thay đổi danh mục không được sửa nghĩa của giao dịch đã chốt

Đổi ảnh, tên giới thiệu hoặc thứ tự danh mục không phải sự kiện thay đổi hàng khách đã mua. Ngừng bán chỉ ngăn một số giao dịch mới theo chính sách; không xóa nghĩa vụ giao, bảo hành, trả hoặc hoàn của đơn đã tồn tại.

Nếu thay dung tích từ 350 ml thành 400 ml, đó là thay đổi có thể làm khác hàng được giao. Không được coi việc sửa mô tả là đủ để biến mọi dòng cũ thành 400 ml. Cần đối tượng hoặc phiên bản phù hợp, giữ được dấu thông tin đã chốt. Tương tự, thay một thành phần của bộ không được âm thầm đổi bộ mà khách đang chờ nhận.

## 3. Đặt quy tắc tại đúng cấp ảnh hưởng

### 3.1. Điều kiện được bán khác điều kiện có thể đáp ứng

Mặt hàng có thể đang hiển thị nhưng tạm không được đặt; cũng có thể được đặt trước dù chưa có hàng sẵn. Cần tách: được công bố, được phép nhận yêu cầu, có nguồn đáp ứng phù hợp và đã được giữ cho giao dịch cụ thể. Tên hoặc mã tồn tại không chứng minh tất cả bốn điều kiện.

Ví dụ, sản phẩm cốc có hai màu. Màu trắng có ảnh và mô tả để khách tham khảo nhưng tạm ngừng nhận mới. Màu xanh được bán với lượng khả dụng hữu hạn. Hệ thống phải từ chối hoặc đưa đúng lựa chọn thay thế để khách xác nhận; không đổi trắng thành xanh chỉ để giữ đơn thành công.

### 3.2. Giá và ưu đãi phải nêu phạm vi

Giá có thể phụ thuộc mặt hàng, bên bán, kênh, thời điểm, số lượng hoặc điều kiện khách. Không dùng giá của sản phẩm cha để tính cho mọi quy cách. Đơn giá của một gói là giá cho **một gói**, không tự suy bằng tổng giá lẻ của thành phần.

Ưu đãi cũng cần chỉ rõ áp theo dòng nào. “Giảm cho sản phẩm cốc” có thể có nghĩa áp mọi lựa chọn thuộc dòng cốc; “giảm cho cốc xanh bán chiếc” có thể loại gói ba cốc. Phải xác định rõ quyền dùng ưu đãi trước khi tính, tránh đưa cùng lượng hàng vào hai chương trình vốn loại trừ nhau.

Sau khi chốt, cần giữ được giá và phần ưu đãi phân bổ của từng dòng để giải thích số tiền phải trả và số tiền được hoàn. Không dùng trạng thái danh mục hoặc giá hiện tại làm căn cứ duy nhất cho một đơn quá khứ.

### 3.3. Lượng bán, lượng thực hiện và lượng có thể trả không cùng đơn vị

Giả sử dòng `L2` có một gói ba cốc. Có ít nhất ba con số khác nhau:

1. Số lượng dòng bán: một gói.
2. Nhu cầu thực hiện: ba chiếc cốc đúng loại.
3. Phần lượng được yêu cầu trả: tùy chính sách có thể là nguyên gói hoặc một số chiếc thuộc gói.

Nếu cho trả một chiếc trong gói, phải có cách liên kết một chiếc đó với đúng dòng và đúng căn cứ phân bổ. Nếu chỉ cho trả nguyên gói, không tự chia giá cho ba rồi kết luận khách có quyền hoàn một chiếc. Phép chia tiền hỗ trợ tính toán nhưng không tự tạo chính sách trả hàng.

Quy tắc giữ hàng cũng cần cùng đơn vị cơ sở. “Hai chiếc và một gói ba chiếc” tương đương năm chiếc dùng chung tài nguyên, không phải ba đơn vị tồn. Không cộng tổng giỏ bằng cách đếm dòng hoặc cộng các số lượng mang đơn vị khác nhau.

## 4. Nối danh mục với giỏ, dòng đơn và hậu mãi

Một dòng đơn phải nối được lựa chọn mua, tài nguyên thực hiện, bằng chứng tiền và chính sách của đúng giao dịch. Không nhất thiết sao chép toàn bộ danh mục vào mỗi đơn, nhưng phải giữ đủ căn cứ để tái dựng điều đã được chấp nhận mà không phụ thuộc vào danh mục hiện tại.

| Phạm vi | Thông tin nghiệp vụ tối thiểu cần truy vết | Lỗi nếu thiếu |
|---|---|---|
| Dòng giỏ | Mặt hàng cụ thể, lựa chọn có ảnh hưởng, đơn vị bán, lượng, bên bán khi có | Hai quy cách khác nhau bị gộp chỉ vì cùng tên hoặc SKU |
| Bản tính được xác nhận | Đơn giá theo đơn vị bán, quyền ưu đãi, giảm phân bổ, phí và điều kiện | Khách xác nhận giá chiếc nhưng bị thu giá hộp hoặc bị đổi tổng ngầm |
| Dòng đơn đã chốt | Định danh mặt hàng và dấu thông tin cam kết, lượng/đơn vị, giá và chính sách liên quan | Đổi danh mục làm lịch sử và quyền hoàn thay đổi |
| Phân bổ thực hiện | Dòng bán nào cần tài nguyên gì, hệ số quy đổi, kho và phần lượng | Gói ghép giữ thiếu hoặc hai cách bán giữ cùng một lượng hai lần |
| Giao nhận | Phần lượng thực giao thuộc dòng nào, gồm thành phần nào | Chỉ một kiện hoàn tất nhưng toàn bộ dòng được báo đã nhận |
| Yêu cầu trả/hoàn | Dòng và phần lượng gốc, căn cứ chấp nhận, tiền đã thu/đã dành cho hoàn/đã hoàn | Cùng SKU ở hai dòng nhưng hoàn theo nhầm giá hoặc vượt phần còn lại |

Một SKU xuất hiện ở hai dòng có thể hợp lệ. Trong ví dụ sắp tới, cốc bán chiếc và gói ba chiếc cùng lấy từ `COC-X-350` nhưng có giá phân bổ khác nhau. Không gộp lịch sử chỉ bằng SKU. Cần giữ nguồn gốc phần lượng và quy tắc hậu mãi của dòng, đồng thời tránh tạo hai bản ghi bán chỉ vì một dòng được chia qua hai kho.

```mermaid
flowchart TD
    A["Khách xem dòng sản phẩm"] --> B["Chọn mặt hàng và đơn vị bán"]
    B --> C["Xác định chào bán và điều kiện được mua"]
    C --> D["Tính giá và quyền dùng ưu đãi theo dòng"]
    D --> E["Khách xác nhận đúng bản tính"]
    E --> F["Quy đổi nhu cầu sang tài nguyên thực hiện"]
    F --> G{"Giữ đủ theo chính sách?"}
    G -->|Không| H["Báo không đáp ứng và xử lý phần giữ dở"]
    G -->|Có| I["Chốt dòng đơn và theo dõi thanh toán"]
    I --> J["Giao đúng phần lượng của từng dòng"]
    J --> K["Xét trả và hoàn theo dòng gốc"]
    K --> L["Đối soát lượng, tiền và khả năng bán lại"]
```

Sơ đồ mô tả một lựa chọn của cửa hàng mẫu: kiểm đủ giữ trước khi chốt thành công. Nếu hệ thống thực tế có thứ tự khác, vẫn phải chỉ rõ khi nào phát sinh cam kết, tiền và nghĩa vụ xử lý phần thất bại. Không dùng thứ tự trong sơ đồ làm giả định ngầm cho mọi nền tảng.

## 5. Ví dụ hoàn chỉnh: cùng một cốc được bán chiếc và bán gói

### 5.1. Danh mục và các quy tắc giả định

Cửa hàng Mây có bộ dữ liệu học tập sau. Tên, mã, giá và chính sách đều là giả định của ví dụ, không mô tả một nền tảng có sẵn.

| Cấp | Mã làm việc | Định nghĩa |
|---|---|---|
| Sản phẩm | `P-COC` | Dòng Cốc gốm Mây 350 ml, có xanh và trắng |
| Mặt hàng | `I-X-1` | Một chiếc cốc xanh 350 ml |
| Mặt hàng | `I-X-3` | Một gói ba chiếc cốc xanh 350 ml, ghép khi thực hiện |
| Mặt hàng | `I-T-1` | Một chiếc cốc trắng 350 ml |
| Tài nguyên mang SKU | `COC-X-350` | Cốc xanh 350 ml, đơn vị tồn cơ sở là chiếc |
| Tài nguyên mang SKU | `COC-T-350` | Cốc trắng 350 ml, đơn vị tồn cơ sở là chiếc |
| Sản phẩm | `P-TRA` | Dòng Trà sen Mây |
| Mặt hàng | `I-TRA-100` | Một hộp trà sen 100 g |
| Tài nguyên mang SKU | `TRA-SEN-100` | Hộp trà sen 100 g, đơn vị tồn cơ sở là hộp |

Quy tắc quy đổi: một `I-X-1` cần một `COC-X-350`; một `I-X-3` cần ba `COC-X-350`; một `I-TRA-100` cần một `TRA-SEN-100`. Gói ba cốc không có tồn độc lập. Cửa hàng cho phép ghép gói từ hai kho, nhưng phải giao đủ ba chiếc đúng màu; dữ liệu kiện phải liên kết được từng phần với dòng gói.

Tồn khả dụng đầu ca: cốc xanh ở Hà Nội có bốn chiếc, ở TP.HCM có hai chiếc; trà sen ở Hà Nội có ba hộp. Các số này đã loại phần giữ khác và phần không được bán. Không có thay đổi ngoài giao dịch được mô tả trong luồng thành công.

Đơn giá: cốc bán chiếc 100.000 đồng/chiếc, gói ba cốc 285.000 đồng/gói, trà 120.000 đồng/hộp. Mã ưu đãi giảm 10% trên mọi tiền hàng của giỏ này, không có trần, không giảm phí giao. Phí giao cố định cho ca hai kho là 30.000 đồng; các giá đã là giá người mua phải trả, không cộng khoản khác trong ví dụ.

Chính sách hậu mãi giả định cho nhánh thành công: khách được trả một chiếc thuộc gói nếu đáp ứng điều kiện; tiền giảm của gói chia đều cho ba chiếc; không tính lại ưu đãi của hàng còn giữ; không hoàn phí giao đã thực hiện. Việc chấp nhận trả và kiểm tra hàng trả được coi đạt trong nhánh tính hoàn; một bài toán khác có chính sách khác phải được tính riêng.

### 5.2. Giỏ và bản tiền được khách chấp nhận

| Dòng | Mặt hàng | Lượng theo đơn vị bán | Tiền trước giảm | Giảm phân bổ | Tiền hàng khách trả | Nhu cầu thực hiện |
|---|---|---:|---:|---:|---:|---|
| `L1` | `I-X-1` | 2 chiếc | 200.000 | 20.000 | 180.000 | 2 cốc xanh |
| `L2` | `I-X-3` | 1 gói | 285.000 | 28.500 | 256.500 | 3 cốc xanh |
| `L3` | `I-TRA-100` | 1 hộp | 120.000 | 12.000 | 108.000 | 1 hộp trà |
| **Tổng tiền hàng** | | | **605.000** | **60.500** | **544.500** | **5 cốc xanh và 1 hộp trà** |

Tổng phải trả là **574.500 đồng** sau khi cộng phí giao 30.000 đồng. Không ghi “bốn sản phẩm” làm lượng cần giữ: tổng số lượng dòng là `2 + 1 + 1`, nhưng cộng như vậy trộn chiếc, gói và hộp, không trả lời được nhu cầu kho.

Mỗi cốc của `L1` có tiền hàng thực trả 90.000 đồng. Mỗi cốc thuộc `L2` có tiền hàng thực trả `256.500 / 3 = 85.500 đồng`. Cùng SKU thực hiện nhưng không cùng căn cứ tiền. Trong ca này phép chia không phát sinh phần lẻ; ca có phần lẻ cần quy tắc làm tròn và phân bổ sao cho tổng phần bằng đúng tổng dòng, không để quyền hoàn tự tăng do làm tròn nhiều lần.

### 5.3. Kết quả giữ và phân bổ giao

| Dòng bán | Hà Nội | TP.HCM | Tổng nhu cầu đã giữ |
|---|---:|---:|---:|
| `L1`, bán chiếc | 2 cốc xanh | 0 | 2 chiếc |
| `L2`, gói ba cốc | 2 cốc xanh | 1 cốc xanh | 3 chiếc |
| `L3`, trà | 1 hộp trà | 0 | 1 hộp |

Sau giữ, Hà Nội còn 0 cốc xanh và 2 hộp trà khả dụng; TP.HCM còn 1 cốc xanh khả dụng. Dòng `L2` vẫn là **một gói được bán**, có ba chiếc cần thực hiện. Hai phần phân bổ qua kho không biến nó thành hai gói, không nhân đôi giảm giá và không tạo thêm hai nghĩa vụ thu tiền.

Nếu kiện Hà Nội đến trước, dòng gói mới có hai trong ba chiếc được giao theo bằng chứng tương ứng, chưa đủ kết luận khách nhận đủ gói. Dữ liệu theo dõi phải thể hiện phần lượng còn ở kiện TP.HCM; không ép trạng thái của một kiện thành trạng thái hoàn tất mọi dòng nó có liên quan.

### 5.4. Nhật ký đầu-cuối có thể bàn giao cho kiểm thử

| Mốc | Thay đổi thực tế | Kết quả phải truy vết |
|---|---|---|
| Khách xem sản phẩm | Chưa có lựa chọn đủ chốt | Không giữ cốc chỉ vì trang `P-COC` được mở |
| Khách chọn và xác nhận giỏ | Chọn `I-X-1`, `I-X-3`, `I-TRA-100` cùng lượng cụ thể | Lưu đúng đơn vị bán, bản giá và tổng 574.500 đồng được chấp nhận |
| Tiếp nhận yêu cầu `R-101` | Quy đổi sang 5 cốc xanh và 1 hộp trà | Giữ theo đúng bảng kho, không trừ thêm “tồn gói” không tồn tại |
| Chấp nhận đơn `O-101` | Đủ điều kiện của luồng toàn giỏ | Chốt ba dòng, nguồn thực hiện và căn cứ tiền; liên kết yêu cầu gốc |
| Xác nhận thanh toán | Có bằng chứng thu đủ 574.500 đồng | Ghi thu một lần; chưa coi hàng đã giao chỉ vì đã thu |
| Giao hai kiện | Hoàn thành phần lượng theo từng kho | Đủ năm cốc và một hộp trà mới khớp toàn bộ nhu cầu; không mất liên kết dòng |
| Khách yêu cầu trả | Chọn một chiếc thuộc `L2` theo chính sách | Xét đúng lượng còn có thể trả của `L2`, gồm cả phần đã dành cho yêu cầu khác đang xử lý |
| Duyệt và thực hiện hoàn | Nghĩa vụ hoàn tiền hàng của một chiếc trong gói | Số được hoàn 85.500 đồng; chưa báo đã hoàn khi mới gửi yêu cầu |
| Xác nhận hoàn xong | Có bằng chứng hoàn thành khoản 85.500 đồng | Tổng thực chi còn 489.000 đồng; theo dõi kết quả hàng trả riêng với kết quả tiền |

Đối soát cuối: `574.500 − 85.500 = 489.000 đồng`. Kiểm tra từ phần khách còn giữ: 180.000 của hai cốc bán chiếc + 171.000 của hai cốc còn trong dòng gói + 108.000 của trà + 30.000 phí giao = 489.000 đồng.

Một chiếc trả thuộc `L2` không được hoàn 90.000 đồng của `L1`, dù cốc vật lý mang cùng SKU. Nếu thiếu căn cứ xác định nó thuộc dòng bán nào, phải có quy tắc xác minh hoặc giải quyết được chốt; không chọn dòng có tiền hoàn lớn nhất một cách ngầm định. Khi đã có căn cứ của nhánh này là `L2`, phải thực hiện đúng 85.500 đồng.

Việc khách gửi yêu cầu trả, được duyệt trả hoặc được hoàn tiền chưa tự chứng minh hàng đã có thể bán lại. Nếu một cốc được nhận về nhưng cần kiểm tra, nó vào phần lượng chờ kiểm tra theo quy trình. Chỉ tăng khả dụng khi có bằng chứng và quy tắc cho phép; không cộng sẵn một chiếc vào lượng bán ngay tại thời điểm hoàn tiền.

### 5.5. Những lựa chọn phân tích làm ví dụ không bị sai

1. **Tách sản phẩm khỏi mặt hàng:** trang cốc không tự quyết màu và quy cách. Khách chấp nhận `I-X-1` hay `I-X-3` thì hợp đồng dòng phải giữ được lựa chọn đó.
2. **Cho nhiều cách bán dùng chung tài nguyên:** kiểm tra tổng nhu cầu năm chiếc mới bảo vệ được tồn; hai mã mặt hàng không tạo hai nguồn hàng độc lập.
3. **Tách dòng thương mại khỏi phần thực hiện:** một gói chia qua hai kho vẫn có một bộ điều kiện giá đã chốt, đồng thời có nhiều phần lượng giao cần theo dõi.
4. **Giữ tiền phân bổ ở đúng dòng:** cùng SKU nhưng tiền hoàn khác nhau vì đơn vị bán và giá gói khác giá chiếc. Lấy lại giá hiện tại không tái dựng được cam kết này.
5. **Tách chiều hàng và tiền:** hoàn thành khoản hoàn không thay thế kiểm tra hàng trả; giữ hàng thành công không thay thế bằng chứng thu tiền hoặc nhận đủ.

### 5.6. Các nhánh ngoại lệ độc lập

- **Hai khách tranh chiếc còn lại:** sau phần giữ của `O-101`, TP.HCM còn đúng một cốc xanh. Hai khách khác cùng mua một `I-X-1`, không có giữ trước. Chỉ một yêu cầu được giữ chiếc đó tại cùng thời điểm. Không cộng tồn vào khả năng bán chỉ vì yêu cầu thứ hai chọn cùng sản phẩm nhưng đi từ trang hoặc kênh khác.
- **Gửi lại `R-101`:** cùng chủ thể, mã và nội dung đã được tiếp nhận phải quay về giao dịch ban đầu hoặc tiến độ của nó. Không tạo thêm đơn và thêm năm phần giữ cốc. Nếu dùng lại mã nhưng đổi `L2` thành hai gói, trả kết quả xung đột theo thiết kế, không sửa âm thầm yêu cầu cũ.
- **Không đủ để ghép gói:** nếu chỉ còn hai cốc xanh và khách chọn một gói ba, không được lấy tổng tồn của cả màu trắng để coi đủ. Với chính sách toàn giỏ, xử lý phần giữ dở theo luồng thất bại; nếu có lựa chọn thay thế phải đưa khách chấp nhận điều kiện mới.
- **Đổi tên và tăng giá sau khi bán:** cửa hàng đổi tên trang và tăng giá cốc lẻ lên 110.000 đồng. `O-101` vẫn giữ đúng lựa chọn, dấu thông tin, giá và phân bổ của lúc chốt. Khoản hoàn một cốc `L2` vẫn theo 85.500 đồng của ca gốc, không lấy giá mới nhân tỷ lệ.

## 6. Tiêu chí nghiệm thu cho ba lớp nhận diện

Các tiêu chí sau dùng đúng chính sách và dữ kiện của cửa hàng mẫu, không khẳng định mọi hệ thống phải chọn cùng chính sách.

### AC1. Chưa chọn đủ quy cách thì chưa có dòng mua xác định

**Given** khách đang ở `P-COC` nhưng chưa chọn màu hoặc đơn vị bán, **When** gửi thao tác thêm hàng, **Then** hệ thống yêu cầu hoặc xác định rõ lựa chọn hợp lệ theo thiết kế trước khi tạo dòng có thể chốt; không tự hứa một quy cách khác với điều khách thấy.

### AC2. Gói ba dùng đúng lượng của nguồn dùng chung

**Given** khách chọn hai `I-X-1` và một `I-X-3`, **When** tính nhu cầu giữ, **Then** tổng nhu cầu cốc xanh là năm chiếc. Không tính ba chiếc do cộng số lượng dòng; không tính tám chiếc do vừa giữ thành phần vừa giữ một tồn gói tự tạo.

### AC3. Không gộp chỉ vì cùng mã kho

**Given** `L1` và `L2` cùng sử dụng `COC-X-350` nhưng khác đơn vị bán và giá, **When** chuẩn bị dòng đơn, **Then** vẫn truy được hai lựa chọn và hai bộ tiền phân bổ. Kho có thể tổng hợp nhu cầu để thực hiện, nhưng việc tổng hợp không xóa nguồn gốc dòng thương mại.

### AC4. Tranh đơn vị cuối giữa các cách bán

**Given** chỉ còn ba cốc xanh khả dụng, khách A mua một gói ba và khách B mua một cốc lẻ, **When** hai yêu cầu cạnh tranh giữ hàng theo chính sách không bán vượt, **Then** không thể có tổng bốn chiếc giữ hợp lệ đồng thời. Nếu A giữ trước thì B không có chiếc; nếu B giữ trước thì A chưa đủ gói, trừ khi xuất hiện nguồn bổ sung hợp lệ theo quy trình.

### AC5. Gửi lại không nhân tác động của một lựa chọn mua

**Given** `R-101` đã tạo kết quả cho ba dòng của `O-101`, **When** cùng chủ thể gửi lại đúng mã và nội dung, **Then** trả đúng giao dịch/tiến độ cũ, không tạo đơn mới, không giữ thêm hàng và không khởi tạo khoản thu độc lập. Nội dung khác dưới cùng mã phải được phát hiện, không được xem là gửi lại hợp lệ.

### AC6. Trả một phần theo dòng gốc

**Given** đã thu đủ và đã giao đủ theo ca mẫu, một cốc thuộc `L2` được chấp nhận trả, **When** tính tiền hoàn, **Then** ghi nghĩa vụ 85.500 đồng, không phải 90.000, 95.000 hay 100.000 đồng. Gửi lại cùng yêu cầu không tăng số lượng được chấp nhận trả và không tạo thêm khoản hoàn. Yêu cầu mới phải xét cả lượng/tiền đã dành cho yêu cầu đang xử lý để không vượt phần còn lại.

### AC7. Danh mục thay đổi không làm thay đổi lịch sử

**Given** giá, tên hoặc trạng thái bán hiện tại của mặt hàng thay đổi sau `O-101`, **When** khách xem đơn hoặc hệ thống xử lý trả/hoàn, **Then** hiển thị và tính theo căn cứ giao dịch đã chốt, đồng thời vẫn truy được mặt hàng gốc. Không xóa nghĩa vụ chỉ vì mặt hàng bị ẩn khỏi danh mục bán mới.

### AC8. Chia kho và nhận hàng trả có phạm vi riêng

**Given** một gói được phân bổ hai chiếc từ Hà Nội và một chiếc từ TP.HCM, **When** mới có bằng chứng giao phần Hà Nội, **Then** không báo nhận đủ ba chiếc của gói. Sau hậu mãi, chỉ tăng khả dụng cho hàng trả khi đạt điều kiện tái bán, không dựa riêng vào trạng thái hoàn tiền.

## Lỗi thường gặp và cách sửa

| Cách làm dễ sai | Hệ quả nghiệp vụ | Cách sửa cụ thể |
|---|---|---|
| Dùng tên “Cốc Mây” làm khóa lựa chọn mua | Khác màu, dung tích hoặc gói bị gộp; kho giao sai | Gắn dòng với lựa chọn cụ thể và đơn vị bán; tên chỉ hỗ trợ trình bày |
| Mỗi mặt hàng có mã bán riêng nên tạo tồn riêng dù dùng cùng cốc | Bán vượt cùng lượng vật lý qua chiếc và gói | Lập ánh xạ tài nguyên và hệ số; giữ trên nguồn khả dụng dùng chung |
| Cộng số lượng của mọi dòng để ra lượng kho | Hai chiếc cộng một gói thành ba chiếc | Quy đổi từng dòng về đúng đơn vị tài nguyên trước khi tổng hợp |
| Chỉ lưu SKU trên đơn, bỏ giá gói và quy tắc phân bổ | Không biết cốc được trả thuộc dòng giá 90.000 hay 85.500 đồng | Giữ liên kết dòng gốc, đơn vị bán, giá và ưu đãi đã chốt |
| Sửa mô tả biến thể để thay hàng trong đơn đang chờ | Khách nhận hàng khác cam kết mà không chấp nhận | Tách thay đổi danh mục khỏi thay đổi giao dịch; quản lý phiên bản hoặc đối tượng phù hợp |
| Dùng mã vạch quét được làm bằng chứng cho mọi đơn vị bán | Quét hộp nhưng trừ chiếc, hoặc áp giá chiếc cho hộp | Xác minh mã đang nhận diện quy cách nào và đối chiếu đơn vị bán/đơn vị kho |
| Lấy mã nội bộ giống nhau của hai nhà bán làm cùng một nguồn tồn | Giữ hoặc hoàn sang phạm vi của bên khác | Luôn xác định phạm vi sở hữu mã, chào bán và nguồn thực hiện; không nối chỉ bằng chuỗi |
| Hoàn tiền là tự cộng hàng lại vào khả dụng | Bán lại hàng chưa nhận, lỗi hoặc chưa kiểm tra | Theo dõi luồng hàng trả và điều kiện tái bán riêng với kết quả tiền |

## Bài thực hành

### Bài 1. Phân loại và lập quan hệ cho hộp hai chiếc

Cửa hàng giới thiệu dòng “Bình giữ nhiệt An”, có dung tích 500 ml và 750 ml. Hàng 500 ml màu đen dùng mã nội bộ `BINH-D-500`, đơn vị tồn là chiếc. Cửa hàng bán chiếc 500 ml màu đen và bán hộp hai chiếc cùng loại; hộp được ghép khi có đơn, không có tồn riêng. Bình 750 ml chưa được giao mã và chưa được phép nhận mua trong ca này.

Hãy xác định sản phẩm giới thiệu, hai mặt hàng đủ điều kiện bán, tài nguyên và hệ số thực hiện của mỗi mặt hàng. Một khách chọn một chiếc và hai hộp thì cần giữ bao nhiêu chiếc? Nêu vì sao việc tên “750 ml” xuất hiện trên trang chưa đủ để chấp nhận một đơn 750 ml.

### Bài 2. Cùng SKU nhưng hai căn cứ tiền hoàn

Cửa hàng bán một khăn lẻ giá 80.000 đồng và gói ba khăn cùng loại giá 210.000 đồng. Gói ghép dùng ba chiếc từ cùng mã tồn của khăn lẻ. Khách mua hai khăn lẻ và một gói; mã giảm 10% mọi tiền hàng, không trần; phí giao 25.000 đồng, không được giảm.

Nhánh hậu mãi: cho trả một khăn thuộc gói; giảm gói phân bổ đều; không tính lại ưu đãi của hàng giữ và không hoàn phí giao. Mọi điều kiện trả được coi đã đạt. Tính tiền thu ban đầu, tiền hoàn một khăn thuộc gói và thực chi còn lại. Giải thích tại sao cùng SKU không cho phép lấy tiền thực trả của khăn lẻ để hoàn khăn trong gói.

### Bài 3. Viết kết quả cho chiếc cuối và yêu cầu gửi lại

Một mặt hàng bán chiếc cần một tài nguyên `T`, một gói hai chiếc cần hai `T`, không có tồn gói riêng. Lúc bắt đầu, chỉ có hai `T` khả dụng và không có giữ cũ. A gửi yêu cầu `RA` mua một gói hai; B gửi yêu cầu `RB` mua một chiếc. Chính sách: không bán vượt; gói phải giữ đủ mới được chấp nhận; chỉ khởi tạo thu sau khi giữ đủ. Kết quả của một yêu cầu đã bị từ chối không tự mở lại như một giao dịch mới chỉ vì cùng mã được gửi lại.

Hãy mô tả hai nhánh theo yêu cầu giành giữ trước; lượng còn khả dụng và điều kiện được thu trong mỗi nhánh. Viết tiêu chí cho A gửi lại `RA` cùng nội dung, và cho A dùng lại `RA` nhưng đổi thành mua hai gói. Không suy A thắng chỉ vì tên A xuất hiện trước trong đề.

### Bài 4. Bàn giao gói chia kho khi một phần đang được hoàn

Cửa hàng bán một bút xanh giá 40.000 đồng và gói hai bút xanh giá 70.000 đồng. Hai mặt hàng đều lấy từ tài nguyên `BUT-X`, đơn vị tồn là chiếc, không có tồn gói riêng. Tồn khả dụng đầu ca: Hà Nội hai chiếc, TP.HCM một chiếc. Bút đen có nguồn khác, không được thay cho bút xanh khi khách chưa chấp nhận. Khách mua một bút lẻ ở dòng `D1` và một gói hai ở dòng `D2`; giảm 10% mọi tiền hàng, không trần; phí giao 20.000 đồng không được giảm. Các giá trên không có khoản phải cộng thêm.

Hệ thống đã giữ đủ ba bút, thu đủ tiền một lần và giao từ Hà Nội một bút thuộc `D1`, một bút thuộc `D2`; bút còn lại của `D2` đang trong kiện TP.HCM. Chính sách cho trả theo chiếc đã giao của gói, giảm được chia đều, không tính lại ưu đãi của phần giữ lại và không hoàn phí giao. Một bút đã giao của `D2` được duyệt trả theo yêu cầu `RT1`; khoản hoàn đã khởi tạo nhưng chưa có xác nhận hoàn thành. Khách gửi yêu cầu khác mã `RT2` cho đúng chiếc đang thuộc `RT1`. Hàng trả chưa được nhận về kho.

Hãy bàn giao: (a) bảng ánh xạ hai dòng bán sang nguồn hàng, lượng đã giao và còn đang giao; (b) bảng tiền trước và sau khi khoản hoàn thành công; (c) kết quả xử lý `RT2` và thay đổi danh mục nếu cửa hàng đổi tên bút hoặc ngừng bán gói; (d) ba tiêu chí Given–When–Then bảo vệ phần lượng, tiền và khả năng bán lại. Không suy rằng bút ở kiện TP.HCM đã được giao hoặc rằng khởi tạo hoàn là khách đã nhận tiền.

<details>
<summary>Gợi ý đối chiếu bốn bài thực hành</summary>

**Bài 1.** Dòng Bình giữ nhiệt An là sản phẩm giới thiệu. Hai mặt hàng được mua là một chiếc đen 500 ml và một hộp hai chiếc đen 500 ml. Chúng cùng dùng tài nguyên `BINH-D-500`, lần lượt một và hai chiếc cho một đơn vị bán. Giỏ cần `1 + 2 × 2 = 5 chiếc`. Không có căn cứ nhận 750 ml chỉ vì trang có thông tin về dung tích đó: phải có lựa chọn bán được và nguồn đáp ứng hợp lệ; không được tự thay bằng 500 ml hoặc dùng mã của 500 ml để thực hiện.

**Bài 2.** Tiền trước giảm là `2 × 80.000 + 210.000 = 370.000 đồng`. Giảm dòng khăn lẻ 16.000 đồng, còn 144.000; giảm gói 21.000 đồng, còn 189.000. Tiền hàng sau giảm 333.000; cộng phí giao thành **358.000 đồng thu ban đầu**. Một khăn thuộc gói có tiền thực trả `189.000 / 3 = 63.000 đồng`, nên hoàn **63.000 đồng**. Thực chi còn **295.000 đồng** = 144.000 của khăn lẻ + 126.000 của hai khăn còn trong gói + 25.000 phí giao. Khăn lẻ có tiền thực trả 72.000 đồng/chiếc; áp số đó cho khăn của gói sẽ hoàn sai 9.000 đồng. SKU giúp xác định hàng, không thay thế nguồn gốc giá và ưu đãi của dòng.

**Bài 3.** Nếu A giữ đủ trước, `RA` giữ hai `T`, A có thể đi tiếp tới khởi tạo thu theo đề, B không đủ một `T` để giữ; khả dụng còn 0. Nếu B giữ trước, `RB` giữ một `T`, khả dụng còn 1; A chưa đủ gói hai và bị từ chối theo ca này, không được giữ lẻ một chiếc như một gói thành công. B có thể đi tiếp tới khởi tạo thu; chưa có dữ kiện xác nhận thu thì không ghi đã thu tiền. Mỗi yêu cầu giữ thành công vẫn phải theo dõi thanh toán và thời hạn giữ của thiết kế thực tế.

**Tiêu chí gửi lại:** Given `RA` đã được tiếp nhận với đúng chủ thể và nội dung mua một gói, When cùng yêu cầu được gửi lại, Then trả giao dịch hoặc kết quả đang có, không giữ thêm hai `T`, không tạo đơn hoặc khoản thu mới. Điều này áp dụng cho cả nhánh thành công, đang xử lý và đã bị từ chối theo chính sách đề. Nếu `RA` được gửi với hai gói, Then phát hiện xung đột nội dung; không sửa giao dịch cũ và không âm thầm coi là mua mới. Một yêu cầu mua mới hợp lệ vẫn phải kiểm tra nguồn khả dụng ở thời điểm đó.

**Bài 4.** Hai dòng mua khác điều kiện thương mại nhưng dùng chung `BUT-X`; tổng nhu cầu là `1 + 1 × 2 = 3 chiếc`. Sau giữ đủ, khả dụng của cả hai kho đều bằng 0. Bút đen không làm tăng khả năng đáp ứng bút xanh. Bảng truy vết tại thời điểm đề bài:

| Dòng | Lượng bán đã chốt | Nhu cầu nguồn | Đã giao | Còn đang giao | Phần đã dành cho trả |
|---|---|---|---|---|---|
| `D1` | 1 chiếc | 1 `BUT-X` từ Hà Nội | 1 chiếc | 0 | 0 |
| `D2` | 1 gói hai chiếc | 1 `BUT-X` từ Hà Nội và 1 từ TP.HCM | 1 chiếc | 1 chiếc | 1 chiếc đã giao, thuộc `RT1` |

Không trừ phần trả khỏi lượng đã từng giao: đó là lịch sử đáp ứng, còn yêu cầu trả là lớp theo dõi riêng. `D2` chưa nhận đủ gói; việc hoàn cho một chiếc không xóa nghĩa vụ đối với chiếc đang giao.

| Thành phần tiền | Kết quả đã có bằng chứng hoặc được duyệt |
|---|---:|
| `D1` sau giảm | 36.000 đồng |
| `D2` sau giảm | 63.000 đồng, tức 31.500 đồng/chiếc |
| Tổng đã thu | 36.000 + 63.000 + 20.000 = **119.000 đồng** |
| Khoản hoàn `RT1` đang xử lý | **31.500 đồng** đã dành cho nghĩa vụ, chưa phải tiền hoàn thành công |
| Tiền thu ròng khi chưa có khoản hoàn thành công | **119.000 đồng** |
| Tiền thu ròng sau khi xác nhận hoàn đúng một lần | **87.500 đồng** = 36.000 + 31.500 + 20.000 |

`RT2` khác mã không tạo thêm một chiếc có thể trả: chiếc đã giao duy nhất của `D2` đang thuộc `RT1`, chiếc còn lại chưa có bằng chứng giao. Theo chính sách đề, không duyệt thêm trả hoặc hoàn cho `RT2`; liên kết và thông báo kết quả phù hợp với yêu cầu đang theo dõi. Không được hoàn 36.000 đồng của dòng bán chiếc chỉ vì cùng SKU. Đổi tên bút hoặc ngừng bán gói chỉ tác động danh mục theo hiệu lực của nó, không sửa nghĩa gói, tiền đã chốt hoặc nghĩa vụ đang giao/hoàn.

Ba tiêu chí có thể viết:

1. **Given** đã giao một trong hai chiếc của `D2` và chiếc đó được dành cho `RT1`, **When** nhận `RT2` cho cùng phần lượng, **Then** không duyệt chiếc thứ hai hoặc khởi tạo thêm hoàn; vẫn giữ phần đang giao theo đúng kiện.
2. **Given** `RT1` đã khởi tạo hoàn 31.500 đồng, **When** chưa có kết quả cuối hoặc nhận lại cùng thông báo đang xử lý, **Then** không ghi khách đã nhận tiền. Khi kết quả hoàn thành hợp lệ đến nhiều lần, chỉ cộng một khoản hoàn 31.500 đồng và thu ròng là 87.500 đồng.
3. **Given** hàng trả chưa được nhận và kiểm tra, **When** khoản hoàn thành công hoặc danh mục được đổi tên, **Then** không tự cộng một chiếc vào khả dụng. Việc tái bán cần bằng chứng hàng và điều kiện riêng, không được lấy thành công ở chiều tiền làm bằng chứng tồn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một chuỗi SKU giống nhau ở hai nhà bán chưa đủ căn cứ nối thành cùng nguồn tồn?
2. Định danh ổn định của hàng và mã nội bộ người vận hành nhìn thấy cần được phân biệt khi nào?
3. Vì sao quét được mã vạch của một hộp chưa chứng minh giá và lượng thực hiện là giá và lượng của một chiếc?
4. Giá “từ 100.000 đồng” trên trang sản phẩm có đủ làm căn cứ thu cho mọi màu và quy cách không? Cần bổ sung điều gì?
5. Vì sao ngừng bán một mặt hàng không đồng nghĩa được xóa liên kết của nó trong đơn cũ?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Mã chỉ có ý nghĩa trong phạm vi được quy định.** Hai nhà bán có thể tự đặt cùng chuỗi cho hàng khác nhau hoặc quản lý hai lượng vật lý độc lập. Cần đối chiếu chủ thể sở hữu, đối tượng, quy cách và nguồn thực hiện; nối bằng chuỗi đơn thuần có thể giữ hàng hoặc xử lý hậu mãi nhầm bên.
2. **Khi mã hiển thị có thể đổi hoặc được tái sử dụng nhưng giao dịch phải giữ đúng đối tượng cũ.** Định danh/liên kết ổn định và dấu thông tin lúc chốt giúp truy lịch sử; việc chuẩn hóa mã không được biến đơn đã bán thành mua một hàng khác. Nếu mã được chọn làm định danh không đổi, phải quản lý việc đổi mã theo hợp đồng đó thay vì ghi đè tùy ý.
3. **Mã quét nhận diện một quy cách cụ thể, không tự quy đổi mọi đơn vị.** Hộp có thể là gói ghép dùng nhiều chiếc hoặc tồn đóng sẵn riêng. Phải biết mặt hàng đã chọn, đơn vị bán, hệ số thực hiện và giá của quy cách; nếu không sẽ trừ thiếu kho hoặc thu/hoàn nhầm tiền.
4. **Không.** Đó có thể là thông tin giới thiệu mức thấp nhất. Cần lựa chọn bán đủ rõ, chào bán, lượng và điều kiện ưu đãi/phí tương ứng, rồi giữ bản tính khách chấp nhận. Giá sản phẩm cha không thay thế bản giá của dòng được mua.
5. **Ngừng bán là thay đổi khả năng nhận giao dịch mới, không hủy lịch sử hoặc nghĩa vụ cũ.** Đơn còn phải giao, trả hay hoàn theo cam kết đã có. Giữ liên kết và dấu thông tin giúp đối soát phần lượng và tiền dù mặt hàng không còn hiển thị để mua mới.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt sản phẩm giới thiệu, lựa chọn bán được và đối tượng mang mã nội bộ bằng các câu hỏi nghiệp vụ cụ thể.
- [ ] Mỗi dòng mua xác định đủ thuộc tính có ảnh hưởng, đơn vị bán và bên bán khi có nhiều bên tham gia.
- [ ] Quy tắc nhận diện mã nêu rõ phạm vi, đối tượng và cách giữ liên kết lịch sử khi đổi mã hoặc ngừng bán.
- [ ] Phân biệt mã nội bộ, mã vạch và định danh bản ghi; quy cách được quét không bị hiểu nhầm thành một đơn vị bán khác.
- [ ] Gói ghép và gói đóng sẵn có mô hình tồn rõ ràng; không làm cùng lượng hàng khả dụng hai lần.
- [ ] Quy đổi lượng từng dòng về đúng tài nguyên và đơn vị cơ sở trước khi kiểm tra hoặc giữ hàng, kể cả nguồn dùng chung.
- [ ] Ca tranh nguồn cuối giữa bán chiếc và bán gói không làm tổng lượng giữ hợp lệ vượt khả dụng.
- [ ] Bản giá, quyền ưu đãi và phân bổ sau chốt gắn đúng dòng; cùng SKU không làm mất căn cứ tiền hoàn khác nhau.
- [ ] Chia kho, giao một phần và trả thành phần đều truy về dòng gốc; xét cả lượng/tiền đang dành cho yêu cầu xử lý.
- [ ] Yêu cầu gửi lại không sinh đơn, giữ hàng hoặc hoàn trùng; trạng thái hoàn tiền không tự tăng khả dụng của hàng trả.

## 7. Ghi nhớ khi bàn giao danh mục cho giao dịch

Mỗi dòng khách được phép mua phải xác định được **thứ gì, quy cách nào, bao nhiêu đơn vị bán và của bên nào khi có nhiều bên bán**. Từ đó mới nối sang giá, quyền ưu đãi, tài nguyên cần giữ và nghĩa vụ thực hiện.

Một sản phẩm có thể dẫn đến nhiều mặt hàng bán được; một mã hàng nội bộ có thể được dùng cho nhiều cách bán hoặc nhiều vị trí tồn trong phạm vi đã xác định. Mã và tên không tự tạo thêm lượng hàng. Với đơn đã chốt, phải giữ căn cứ của từng dòng để chia giao, trả một phần và hoàn tiền đúng ngay cả khi danh mục hiện tại đã thay đổi.

## Tài liệu tham khảo

1. [Shopify Help Center — Variants](https://help.shopify.com/en/manual/products/variants). Tra cứu tổ hợp lựa chọn như cỡ/màu, quản lý biến thể và khả năng bán theo kênh; đối chiếu vì sao trang sản phẩm chưa xác định hết lựa chọn giao dịch. Thuật ngữ Shopify là một cách triển khai, không ép mô hình của bài thành schema Shopify.
2. [Shopify Help Center — Using SKUs to manage inventory](https://help.shopify.com/en/manual/products/details/sku). Tra cứu mục đích mã nội bộ, khác biệt với mã vạch và theo dõi cùng biến thể ở nhiều vị trí; dùng để đặt câu hỏi về phạm vi mã, thay vì coi chuỗi SKU là định danh toàn thị trường.
3. [Shopify Help Center — Eligibility and considerations for using product bundles](https://help.shopify.com/en/manual/products/bundles/eligibility-and-considerations). Tra cứu các mục **Inventory** và **Returns**, quan hệ lượng thành phần với khả năng bán gói và cách nhận diện gói. Chính sách trả một chiếc, chia kho và giá trong bài vẫn là giả định được nêu riêng; không suy chúng thành hành vi mặc định của nền tảng.
