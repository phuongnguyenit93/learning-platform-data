# Cho phép một sản phẩm xuất hiện trong nhiều danh mục

> Trọng tâm là cho khách tìm cùng một mặt hàng qua nhiều lối vào mà không nhân bản hàng tồn, giá đã chốt hoặc quyền dùng ưu đãi. Nguyên tắc cốt lõi: danh mục tổ chức cách khám phá và có thể làm căn cứ xét chính sách, nhưng không thay thế định danh sản phẩm, biến thể, chào bán và dòng đơn hàng.

## Mục tiêu học tập

- Phân biệt sản phẩm chuẩn với các vị trí xuất hiện của nó trong danh mục và kết quả tìm kiếm.
- Đặc tả quan hệ nhiều danh mục, quy tắc kế thừa và hiệu lực mà không tạo vòng lặp hoặc bản sao bán hàng.
- Xác định giá phải trả và quyền hưởng ưu đãi khi cùng một dòng đủ điều kiện ở nhiều danh mục.
- Viết tiêu chí nghiệm thu để các lối vào cùng dùng đúng nguồn hàng, kể cả lúc tranh sản phẩm cuối hoặc gửi lại yêu cầu đặt.
- Truy vết danh mục và chính sách đã dùng lúc chốt để giải thích một khoản hoàn từng phần sau khi danh mục thay đổi.

## 1. Nhiều lối vào không có nghĩa là nhiều mặt hàng độc lập

Khách muốn mua cốc có thể mở “Nhà bếp”, “Quà tặng” hoặc “Góc làm việc”. Cửa hàng có lý do hợp lý để đặt cùng một sản phẩm ở cả ba nơi. Nhu cầu nghiệp vụ là tăng khả năng tìm thấy và diễn đạt nhiều ngữ cảnh sử dụng, không phải tạo ba sản phẩm có cùng ảnh rồi cố đồng bộ chúng.

Cần tách các đối tượng trước khi đặc tả thao tác “thêm vào danh mục”:

| Đối tượng | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Sản phẩm | Khách đang xem dòng sản phẩm nào? | Cốc gốm Mộc 350 ml |
| Biến thể hoặc mặt hàng bán được | Khách sẽ nhận đúng lựa chọn nào? | Cốc trắng 350 ml, bán theo chiếc |
| Chào bán | Ai bán, ở điều kiện thương mại nào? | Cửa hàng Mộc bán cốc trắng trên kênh bán lẻ |
| Danh mục | Khách đang khám phá theo nhóm nào? | Nhà bếp, Quà tặng, Góc làm việc |
| Quan hệ xuất hiện | Đối tượng nào được đặt trong nhóm, với hiệu lực nào? | Sản phẩm cốc có mặt trong Quà tặng |
| Nguồn hàng | Lượng nào có thể đáp ứng cam kết bán? | Cốc trắng tại kho Hà Nội và kho Đà Nẵng |
| Dòng giỏ hoặc dòng đơn | Khách chọn mua gì, bao nhiêu và đã chấp nhận điều kiện nào? | Hai chiếc cốc trắng thuộc cùng chào bán |

Một sản phẩm nằm trong ba danh mục vẫn có thể chỉ dẫn tới một mặt hàng bán được và một chào bán trong bối cảnh đã chọn. Lượng cốc trắng không được cộng ba lần chỉ vì có ba thẻ sản phẩm trên website.

Ngược lại, hai vị trí nhìn giống nhau chưa chắc là cùng chào bán. Nếu một nơi bán lẻ một chiếc, nơi khác bán hộp sáu chiếc, hoặc hai nơi thuộc hai nhà bán khác nhau, phải giữ được khác biệt đơn vị bán và chủ thể cam kết. Không gộp chúng chỉ vì cùng tên hoặc ảnh. Bài này xét việc xuất hiện nhiều nơi của **cùng đối tượng chuẩn**, không dùng danh mục để che một sự khác biệt thương mại thực sự.

### 1.1. Những gì được thay đổi theo vị trí

Tên nhóm, thứ tự hiển thị, ảnh giới thiệu theo chiến dịch và lời dẫn có thể khác nhau nếu cửa hàng cho phép. Ví dụ, ở “Quà tặng”, cốc được giới thiệu là quà sinh nhật; ở “Nhà bếp”, lời dẫn nói về dung tích và cách vệ sinh. Những mô tả đó không được âm thầm đổi dung tích, đơn vị bán hoặc phụ kiện đã cam kết.

Nếu vị trí “Quà tặng” cung cấp thêm hộp quà có tính phí, cần nói rõ đó là lựa chọn dịch vụ/phụ kiện hoặc một gói bán khác. Không được dùng cùng định danh dòng rồi để khách nhận hai cấu hình khác nhau mà hệ thống không thể phân biệt khi giao và trả hàng.

## 2. Đặc tả quan hệ danh mục theo phạm vi rõ ràng

### 2.1. Quan hệ nhiều–nhiều và danh tính dùng chung

Về nghiệp vụ, một sản phẩm có thể có nhiều quan hệ danh mục; một danh mục có thể chứa nhiều sản phẩm. Mỗi quan hệ phải trỏ về đối tượng đã có, thay vì tạo một bản sao nội dung bán hàng riêng để giả làm sản phẩm mới.

Một bản mô tả quan hệ có thể gồm các thông tin sau. Đây là mẫu bàn giao BA, không phải yêu cầu triển khai một bảng dữ liệu cụ thể:

| Thông tin | Quyết định cần chốt |
|---|---|
| Đối tượng được xếp | Toàn sản phẩm, một biến thể, một chào bán hay một gói bán? |
| Danh mục đích | Định danh nhóm, không dùng tên hiển thị làm khóa duy nhất |
| Cách tham gia | Gán trực tiếp hay được suy ra từ quy tắc đã công bố? |
| Hiệu lực | Khi nào được đưa vào, khi nào kết thúc, theo múi giờ cấu hình nào? |
| Phạm vi bán | Có khác nhau theo kênh, thị trường hoặc nhóm khách không? |
| Trạng thái | Chờ duyệt, có hiệu lực, ngừng áp dụng hoặc không còn hợp lệ |
| Sắp xếp | Thứ tự hay mức ưu tiên hiển thị trong đúng danh mục |
| Dấu thay đổi | Ai hoặc quy tắc nào thay đổi, phiên bản và lý do nghiệp vụ |

Không bắt buộc mọi cửa hàng cần mọi trường. Nhưng nếu có hai nhóm cùng tên “Quà tặng” ở hai kênh khác nhau, dùng tên làm căn cứ ưu đãi sẽ không đủ để quyết định đúng phạm vi.

### 2.2. Xếp sản phẩm không mặc nhiên xếp mọi biến thể theo cùng quyền lợi

Giả sử sản phẩm cốc có màu trắng và xanh. Cả hai đều có thể xuất hiện ở “Nhà bếp”, nhưng chiến dịch “Quà hè” chỉ áp dụng cho màu trắng. Có thể có hai thiết kế hợp lệ:

1. Danh mục chiến dịch chỉ nhận đúng biến thể trắng.
2. Danh mục nhận sản phẩm cốc để hiển thị, còn chính sách chiến dịch kiểm tra điều kiện màu ở cấp biến thể.

Hai thiết kế cho cùng kết quả thương mại nếu được đặc tả nhất quán. Điều không hợp lệ là thẻ sản phẩm quảng cáo giảm cho cả dòng nhưng khi chọn màu xanh khách mới biết mình không được hưởng, trong khi thông tin không hề giới hạn trước đó.

BA cần ghi riêng **điều kiện được nhìn thấy sản phẩm** và **điều kiện mặt hàng được hưởng chính sách**. Việc sản phẩm xuất hiện trong danh mục ưu đãi không tự chứng minh mọi biến thể hoặc nhà bán đều đủ điều kiện.

### 2.3. Gán trực tiếp và xuất hiện ở danh mục cha

Cửa hàng có cây “Đồ dùng trong nhà → Nhà bếp → Cốc và ly”. Khi cốc được gán vào “Cốc và ly”, trang “Nhà bếp” có thể tổng hợp cả sản phẩm của nhóm con. Đó là quy tắc đọc danh mục, không nhất thiết cần gán lại cốc vào cả ba cấp.

Cần chốt hai điều độc lập:

- Trang nhóm cha có lấy sản phẩm trong nhóm con không?
- Chính sách áp dụng cho nhóm cha có bao gồm nhóm con không?

Không suy điều thứ hai từ điều thứ nhất. Website có thể tổng hợp sản phẩm của nhóm con để khám phá, nhưng một chiến dịch chỉ áp dụng các quan hệ gán trực tiếp đã được duyệt. Với thiết kế nào, bộ kiểm thử phải có trường hợp sản phẩm vừa được gán trực tiếp cho cha vừa xuất hiện qua con: chỉ xuất hiện một lần trong kết quả của cùng danh mục, và một chính sách không được tính hai lần.

Nếu cấu trúc cho phép một nhóm có nhiều cha, hệ thống còn cần phát hiện vòng lặp. “Nhà bếp” không thể vừa là tổ tiên vừa là hậu duệ của “Cốc và ly” trong cùng quan hệ phân cấp. Quan hệ sản phẩm–danh mục nhiều–nhiều không phải lý do chấp nhận vòng lặp giữa các danh mục.

## 3. Từ vị trí khám phá tới dòng giỏ: giữ đúng đối tượng mua

### 3.1. Không dùng đường đi của khách để tạo danh tính hàng

Khách mở cốc từ “Quà tặng”, sau đó quay lại “Nhà bếp” và thêm cùng chào bán, cùng màu trắng. Nếu chính sách giỏ cộng số lượng các dòng tương đương, kết quả là một dòng hai chiếc. Nếu cửa hàng cho phép nhiều dòng vì có ghi chú cá nhân hóa khác nhau, phải có căn cứ phân biệt rõ trong cấu hình dòng.

Không nên tạo hai dòng chỉ vì mã danh mục dẫn vào khác nhau. Nếu làm vậy, các chức năng có thể sai theo dây chuyền:

- Giới hạn hai chiếc mỗi khách bị xét riêng từng lối vào và bị vượt.
- Ngưỡng giảm giá hoặc lượt dùng mã bị tiêu thụ theo số thẻ sản phẩm thay vì lượng mua thực tế.
- Kho tưởng đang có hai nguồn hàng độc lập cho cùng một SKU.
- Trả một chiếc không truy được phần ưu đãi tương ứng vì mỗi dòng giữ một công thức giá khác nhau không có chính sách giải thích.

Thông tin lối vào vẫn có ích để phân tích khám phá hoặc giải thích một chương trình theo đường dẫn nếu cửa hàng chủ động chọn thiết kế đó. Nó nên là ngữ cảnh có dấu vết, không mặc nhiên trở thành một chào bán khác.

### 3.2. Giá phải có căn cứ thương mại, không thay đổi ngẫu nhiên theo màn hình

Trong thiết kế của bài này, cùng chào bán và cùng bộ điều kiện mua có một đơn giá cơ sở, dù khách đi từ danh mục nào. Nếu hai thẻ hiển thị mức khác nhau do bộ nhớ đệm hoặc chương trình đã hết hạn, phiên chốt phải đánh giá lại và thông báo điều kiện thật trước khi khách chấp nhận.

Một cửa hàng có thể chủ động đưa ra giá riêng theo kênh, phân khúc hoặc chiến dịch. Khi đó phải nêu căn cứ lựa chọn, quyền đủ điều kiện, hiệu lực và thông tin khách cần thấy. Không thể giải thích chênh lệch bằng câu “khách bấm từ mục khác” khi không có quy tắc được duyệt và không lưu được căn cứ chốt.

### 3.3. Xuất hiện công khai không đồng nghĩa được quyền mua

Một mặt hàng có thể hiện trong nhóm “Gợi ý quà tặng” nhưng chỉ được giao ở một số khu vực hoặc chỉ bán cho khách doanh nghiệp đủ điều kiện. Ràng buộc bán phải được kiểm tra trên đối tượng và bối cảnh mua, không chỉ trên một trang danh mục. Nếu kiểm tra chỉ đặt ở “Danh mục doanh nghiệp”, khách mở cùng sản phẩm từ “Tất cả sản phẩm” có thể đi vòng qua điều kiện.

Điều kiện không còn đúng cần có kết quả rõ: ẩn, hiện nhưng không mua được, yêu cầu chọn lại địa chỉ hoặc hướng sang chào bán khác. Không tự đổi mặt hàng hoặc nhà bán đã chọn mà không để khách biết phần thay đổi cam kết.

## 4. Ưu đãi theo danh mục: tập hợp đủ điều kiện không phải số lần giảm

### 4.1. Định danh một chính sách, nhiều cách chứng minh đủ điều kiện

Giả sử chương trình KM-HOME giảm 10% cho sản phẩm thuộc “Nhà bếp” **hoặc** “Góc làm việc”. Cốc trắng thuộc cả hai nhóm. Điều kiện là phép “hoặc”: cùng dòng đủ điều kiện KM-HOME một lần, không phải giảm 10% hai lần vì có hai bằng chứng tham gia.

Hồ sơ tính tiền cần phân biệt:

- Tập danh mục liên quan của dòng trong phạm vi đang xét.
- Những chương trình mà dòng thỏa điều kiện.
- Những chương trình thực sự được chọn áp dụng sau quy tắc loại trừ hoặc cộng dồn.
- Số tiền giảm được phân bổ cho dòng và từng phần lượng khi cần hậu mãi.

Một chính sách áp dụng cho hai nhóm không giống hai chính sách độc lập. Nếu thực sự có KM-KITCHEN và KM-GIFT, phải có quy tắc kết hợp: chọn mức lợi hơn, ưu tiên một chương trình, chỉ cho nhập một mã, hay được cộng theo thứ tự đã định. Không tự mặc định cộng mọi giảm giá tìm thấy.

### 4.2. Bảng quyết định mẫu

Trong cửa hàng Mộc của bài học, các chính sách sau là giả định dùng để kiểm thử:

| Tình huống | Kết quả mong đợi |
|---|---|
| Dòng thuộc cả hai nhóm trong cùng điều kiện “Nhà bếp hoặc Góc làm việc” của KM-HOME | KM-HOME chỉ được xét và áp dụng một lần |
| Dòng cùng đủ điều kiện KM-KITCHEN 10% và KM-GIFT 15%; hai chương trình loại trừ nhau | Chọn 15% theo quy tắc lợi hơn đã công bố |
| Dòng chỉ đủ điều kiện 10%, không đủ điều kiện 15% | Không dùng vị trí đang xem để giả định dòng được 15% |
| Chương trình hết hiệu lực trước lúc chốt | Tính lại, thông báo phần thay đổi và yêu cầu xác nhận theo quy trình chốt |
| Quan hệ danh mục thay đổi sau khi đơn đã chốt | Không tính lại quyền lợi của đơn lịch sử theo danh mục hiện tại |
| Khách gửi lại cùng yêu cầu đặt, cùng nội dung đã được tiếp nhận | Theo dõi kết quả cũ, không tiêu thụ thêm lượt ưu đãi hoặc tạo đơn mới |

### 4.3. Ngưỡng và phạm vi tổng tiền cần được nêu rõ

“Giảm 10% đơn từ 600.000 đồng” chưa đủ. Phải xác định ngưỡng xét trước hay sau giảm theo danh mục, tính toàn giỏ hay riêng hàng đủ điều kiện, có gồm phí giao không và chương trình áp dụng trên tiền hàng nào.

Nếu danh mục chứa mặt hàng không được giảm, tổng hiển thị trong nhóm không được dùng làm cơ sở tính tiền cho giỏ một cách máy móc. Cần xét đúng các dòng đang mua. Khi khách bỏ một dòng, ngưỡng có thể không đạt; khi khách trả một phần sau mua, có tính lại ngưỡng hay không là **chính sách hậu mãi riêng**. Không tự lấy công thức giỏ hiện tại để hồi tố đơn đã chốt.

## 5. Tồn kho và trạng thái đơn không bị chia theo danh mục

Tồn có thể phân theo kho, chào bán, nguồn ký gửi hoặc phạm vi phân bổ đã xác nhận. Danh mục “Quà tặng” thường không tạo ra một kho quà tặng riêng. Khi cùng SKU xuất hiện ở nhiều nơi, mọi yêu cầu phải tranh cùng tài nguyên thực sự được quyền bán.

Ví dụ, cốc trắng còn một chiếc khả dụng ở Hà Nội. Khách A đặt từ “Nhà bếp”, khách B đặt từ “Quà tặng”. Nếu cửa hàng không cho bán vượt tồn, chỉ một yêu cầu được giữ chiếc đó. Bên còn lại nhận thiếu hàng hoặc phương án khác theo chính sách, không được nhận lời hứa thành công vì đi qua một trang khác.

Một giao dịch còn có thể giữ hàng ở nhiều kho. Cần tránh hai kiểu đếm sai:

1. Cộng lại cùng lượng tồn cho mỗi quan hệ danh mục rồi coi là tổng có thể bán.
2. Trừ giữ chỗ một lần theo dòng giỏ và trừ thêm lần nữa khi tra được quan hệ danh mục khác của chính dòng đó.

Số lượng mua phải đổi sang đúng đơn vị tài nguyên. Một gói hai cốc và một cốc lẻ có thể cùng tiêu thụ SKU cốc trắng. Việc chúng được xếp ở hai nhóm riêng không tự làm tồn độc lập. Phân tích phải nối được từ mặt hàng bán đến phần lượng cần giữ, rồi từ phần lượng đó tới giao, hủy và trả.

```mermaid
flowchart TD
    A["Khách mở sản phẩm từ một danh mục"] --> B["Xác định sản phẩm, biến thể và chào bán chuẩn"]
    B --> C["Kiểm tra quyền mua và điều kiện theo bối cảnh"]
    C --> D["Tập hợp quan hệ danh mục có hiệu lực"]
    D --> E["Xét mỗi chương trình ưu đãi một lần"]
    E --> F["Chọn kết hợp và phân bổ giảm vào dòng"]
    F --> G["Khách xác nhận bản tính tiền"]
    G --> H["Giữ đúng tài nguyên dùng chung giữa các lối vào"]
    H --> I{"Giữ đủ theo chính sách?"}
    I -->|Không| J["Báo thay đổi và xử lý phần giữ cần hoàn tác"]
    I -->|Có| K["Chốt đơn và căn cứ giá, ưu đãi của từng dòng"]
    K --> L["Theo dõi tiền, giao và hậu mãi theo giao dịch gốc"]
```

Đây là bản đồ quyết định nghiệp vụ. Hệ thống thực tế có thể kiểm tra, giữ và tính lại ở nhiều bước theo thời hạn giữ. Dù chọn thứ tự kỹ thuật nào, không được thu thêm do yêu cầu lặp hoặc giữ cam kết giá đã hết hiệu lực mà không có quy tắc bảo đảm tương ứng.

## 6. Ví dụ hoàn chỉnh: một cốc xuất hiện ở ba nhóm nhưng chỉ có một quyền lợi đã chốt

### 6.1. Danh mục, mặt hàng và nguồn hàng giả định

Cửa hàng Mộc có sản phẩm P-CUP, hai màu trắng và xanh; mỗi màu là một mặt hàng bán theo chiếc. Bài chỉ giao dịch cốc trắng và một bình nước, cùng do Mộc bán trên kênh bán lẻ:

| Mặt hàng | Đơn giá trước ưu đãi | Quan hệ danh mục có hiệu lực trong bối cảnh ví dụ |
|---|---:|---|
| CUP-WHITE, cốc trắng 350 ml | 200.000 đồng/chiếc | Nhà bếp; Quà tặng; Góc làm việc |
| CUP-BLUE, cốc xanh 350 ml | 200.000 đồng/chiếc | Nhà bếp; Góc làm việc; không thuộc nhánh Quà tặng của chiến dịch |
| BOTTLE-600, bình nước 600 ml | 300.000 đồng/bình | Bình nước; Hoạt động ngoài trời |

Thẻ sản phẩm P-CUP có thể dẫn khách chọn màu. Điều kiện giảm theo “Quà tặng” của ví dụ giới hạn ở CUP-WHITE. Khi mở từ nhóm này, thông tin phải nêu rõ “áp dụng màu trắng”, không quảng cáo màu xanh cũng được giảm.

Nguồn hàng cốc trắng trước giao dịch:

| Kho | Tồn vật lý | Đã giữ cho giao dịch khác | Cách ly | Khả dụng |
|---|---:|---:|---:|---:|
| K-HN | 1 | 0 | 0 | 1 |
| K-DN | 2 | 1 | 0 | 1 |
| **Tổng được xét cho lần mua** | **3** | **1** | **0** | **2** |

Giả định không có nguồn hàng khác, cả hai kho được phép đáp ứng địa chỉ của khách, không bán vượt khả dụng. Cửa hàng có đủ một bình nước. Các quan hệ danh mục không làm tổng cốc trắng tăng từ 2 thành 6.

### 6.2. Chính sách tính tiền và hậu mãi

- KM-KITCHEN giảm 10% tiền hàng đủ điều kiện thuộc Nhà bếp.
- KM-GIFT giảm 15% tiền hàng đủ điều kiện của nhánh Quà tặng. Hai chương trình này không cộng dồn; chọn số tiền giảm lớn hơn cho mỗi dòng. Nếu bằng nhau, dùng thứ tự ưu tiên cấu hình để kết quả có thể lặp lại.
- Sau giảm theo dòng, KM-CART giảm thêm 10% tiền hàng của cả giỏ khi tổng tiền hàng **sau giảm theo dòng** đạt từ 600.000 đồng. Không tính phí giao vào ngưỡng hoặc nền giảm.
- Phí giao cho lần mua này là 30.000 đồng. Giá, giảm và phí đã đủ để tính tiền khách trả; không có khoản phải cộng khác trong ví dụ.
- Khi chấp nhận trả một phần, dùng giảm đã phân bổ của phần lượng bị trả, không thu hồi lại ưu đãi của hàng giữ lại. Phí giao ban đầu không hoàn trong nhánh trả một cốc. Chính sách này là giả định học tập, không phải quy tắc mặc định cho mọi cửa hàng.
- Đã xác nhận thu tiền thì việc hoàn theo giao dịch gốc cần kết quả riêng. Yêu cầu đặt, kết quả thu và yêu cầu hoàn gửi lại không được tạo tác động tài chính mới.

### 6.3. Khách đi qua hai danh mục rồi chốt một giỏ

An thêm một CUP-WHITE khi mở “Nhà bếp”, sau đó thêm một CUP-WHITE từ “Quà tặng”. Cửa hàng cộng lượng của cùng chào bán, biến thể và cấu hình dòng. Giỏ cuối là **hai cốc trắng trên L1**, không phải hai sản phẩm chuẩn khác nhau. An thêm một BOTTLE-600 trên L2.

| Dòng | Tiền trước giảm | Giảm theo danh mục được chọn | Sau giảm dòng | KM-CART phân bổ | Tiền hàng khách thực trả |
|---|---:|---:|---:|---:|---:|
| L1: 2 CUP-WHITE | 400.000 | 60.000 từ KM-GIFT | 340.000 | 34.000 | 306.000 |
| L2: 1 BOTTLE-600 | 300.000 | 0 | 300.000 | 30.000 | 270.000 |
| **Tổng** | **700.000** | **60.000** | **640.000** | **64.000** | **576.000** |

L1 đủ điều kiện cả KM-KITCHEN lẫn KM-GIFT nhưng chỉ nhận 15%, tương đương 60.000 đồng; không nhận thêm 40.000 đồng từ chương trình bị loại. Tiền hàng sau giảm dòng là 640.000 đồng, đạt ngưỡng KM-CART. Tổng khách phải trả là **576.000 + 30.000 = 606.000 đồng**.

Hai cốc có cùng điều kiện giá nên được phân bổ đều: mỗi cốc có 30.000 giảm danh mục và 17.000 giảm giỏ, thực trả **153.000 đồng**. Với ca không chia hết đơn vị tiền, hệ thống cần quy tắc làm tròn và phân bổ phần dư có thể tái hiện; tổng giảm các phần phải bằng tổng giảm dòng, không tự tạo hoặc mất một đồng qua các lần trả.

### 6.4. Nhật ký đầu-cuối cần bàn giao

| Mốc | Hàng và danh tính | Tiền, chính sách và kết quả cho khách |
|---|---|---|
| Khám phá | P-CUP xuất hiện ở Nhà bếp, Quà tặng và Góc làm việc | Các lối vào chỉ về đúng lựa chọn chuẩn, không tạo giá cơ sở khác nhau vô cớ |
| Chốt giỏ | L1 hai cốc trắng; L2 một bình | An thấy bản tính 606.000 đồng và điều kiện trả của ví dụ |
| Chấp nhận giao dịch | Giữ một cốc K-HN và một cốc K-DN, cùng một bình đúng nguồn | Căn cứ ưu đãi ghi KM-GIFT và KM-CART đã áp dụng; KM-KITCHEN không được cộng thêm |
| Thu tiền | Giữ còn hiệu lực theo chính sách | Ghi đã thu 606.000 đồng khi có bằng chứng phù hợp; gửi lại yêu cầu không thu lần hai |
| Giao hàng | Cốc của hai kho có thể nằm trong hai kiện; dòng thương mại vẫn là L1 hai chiếc | Không dùng việc giao một kiện để xác nhận mọi phần lượng đã giao |
| Thay đổi danh mục | Quản trị ngừng xếp CUP-WHITE ở Quà tặng sau khi đơn đã chốt | Đơn gốc vẫn giữ căn cứ giảm 15% và phân bổ cũ; giỏ mua mới sẽ được xét theo điều kiện hiện tại |
| Chấp nhận trả | An đã nhận đủ và được chấp nhận trả một cốc của L1 | Quyền hoàn là 153.000 đồng tiền hàng; phí giao không hoàn theo nhánh này |
| Thực hiện hoàn | Một yêu cầu hoàn gắn đúng dòng, phần lượng và giao dịch thu | Trong lúc chưa rõ kết quả ghi đang xử lý, không gửi thêm khoản hoàn độc lập |
| Hoàn thành | L1 đã trả một trong hai cốc, bình không bị trả | Đã hoàn 153.000 đồng; thu ròng còn 453.000 đồng. Gửi lại trả kết quả cũ, không hoàn trùng |

Đối chiếu sau hoàn: cốc giữ lại 153.000 + bình 270.000 + phí giao 30.000 = **453.000 đồng**. Không dùng giá cốc đang niêm yết sau khi bỏ danh mục Quà tặng để tính lại khoản hoàn của đơn này.

Cốc trả lại chưa tự trở thành hàng khả dụng. Phải kiểm nhận chất lượng và xác định kho nhận theo quy trình của cửa hàng. Gỡ một quan hệ danh mục cũng không phải sự kiện nhập hoặc xuất kho.

### 6.5. Vì sao chọn các quyết định này?

1. **Dùng chung định danh mặt hàng:** hai lần thêm từ hai nhóm vẫn nối về cùng tài nguyên. Cửa hàng giữ đúng hai cốc, không giữ bốn hoặc sáu.
2. **Tách đủ điều kiện khỏi áp dụng:** có hai chương trình theo nhóm không đồng nghĩa có hai khoản giảm. Bảng tính giải thích được vì sao 15% được chọn và 10% bị loại.
3. **Lưu căn cứ lúc chốt:** thay đổi cách trưng bày sau đó không làm lịch sử mua và quyền hoàn chuyển sang công thức mới.
4. **Tách dòng thương mại khỏi kiện giao:** hai kho không làm L1 trở thành hai chương trình giá độc lập hoặc làm khách mất quyền trả đúng một chiếc.
5. **Giữ số lượng và tiền đang xử lý:** khi yêu cầu trả/hoàn đã được tiếp nhận, phải tính phần lượng và tiền đã dành cho yêu cầu đang mở để yêu cầu mới không hoàn vượt, dù mã yêu cầu khác nhau.

### 6.6. Các nhánh ngoại lệ độc lập

Các nhánh sau thay một phần bối cảnh của luồng chính, không cộng dồn kết quả tiền với nhau:

- **Khách đổi sang cốc xanh trước chốt:** xanh không có quyền KM-GIFT trong ví dụ. Hai cốc xanh nhận KM-KITCHEN 40.000, còn 360.000; cộng bình 300.000 thành 660.000, đủ KM-CART 66.000. Tiền hàng còn 594.000, cộng phí giao 30.000 thành **624.000 đồng**. Khách cần thấy và xác nhận điều kiện mới; không giữ 606.000 chỉ vì đi vào từ Quà tặng.
- **Khách bỏ bình trước chốt:** hai cốc trắng sau KM-GIFT còn 340.000, dưới ngưỡng KM-CART. Nếu phí giao vẫn 30.000 theo giả định nhánh này, tổng mới là **370.000 đồng**. Không giữ thêm 10% toàn giỏ từ bản tính cũ.
- **Hai khách tranh cốc cuối từ hai nhóm:** đặt bối cảnh độc lập chỉ còn một cốc khả dụng, hai yêu cầu mỗi yêu cầu mua một chiếc. Chỉ một yêu cầu được giữ hợp lệ. Cùng danh mục hay khác danh mục không làm thay đổi bất biến tổng giữ không vượt một.
- **Danh mục hết hiệu lực khi giỏ chưa chốt:** giỏ cũ không phải cam kết được hưởng giảm mãi. Tính lại và cho khách biết thay đổi trước điểm chấp nhận. Nếu cửa hàng có bảo đảm giá trong một phiên còn hiệu lực, phải áp đúng phạm vi và thời hạn đã công bố, không suy ra bảo đảm từ bộ nhớ đệm.

## 7. Tiêu chí nghiệm thu theo kết quả quan sát được

Các tiêu chí dùng chính sách giả định trong bài. Hệ thống có thể chọn cách lưu khác, nhưng phải chứng minh được cùng kết quả.

### AC1 — Một quan hệ mới không tạo mặt hàng hay tồn mới

**Given** CUP-WHITE đã có ở Nhà bếp và khả dụng hai chiếc, **When** quản trị thêm quan hệ Quà tặng, **Then** mặt hàng và chào bán chuẩn không đổi; khả dụng vẫn hai chiếc; không phát sinh một nguồn tồn độc lập chỉ từ thao tác xếp nhóm.

### AC2 — Loại trùng khi tổng hợp từ nhiều nhánh

**Given** sản phẩm được gán trực tiếp cho Nhà bếp và đồng thời có mặt qua nhóm con Cốc và ly, **When** khách xem danh sách Nhà bếp theo quy tắc gồm nhóm con, **Then** cùng đối tượng hiển thị không bị lặp do hai đường đi. Nếu có nhiều chào bán cần hiển thị, giao diện phải giải thích khác biệt thực sự thay vì coi mọi bản sao là trùng.

### AC3 — Quyền biến thể không bị mở rộng từ ảnh sản phẩm

**Given** trang Quà tặng giới hạn chương trình 15% ở CUP-WHITE, **When** khách chọn CUP-BLUE, **Then** hệ thống hiện điều kiện của xanh và tính theo nhánh phù hợp; không cấp 15% chỉ vì trang nguồn là Quà tặng.

### AC4 — Một chính sách không giảm hai lần

**Given** KM-HOME áp dụng Nhà bếp hoặc Góc làm việc và cốc thuộc cả hai, **When** tính tiền một dòng, **Then** mỗi phần lượng chỉ nhận tác động của KM-HOME một lần. Nếu có nhiều chương trình độc lập, áp quy tắc kết hợp đã chốt, không suy từ số danh mục trùng khớp.

### AC5 — Hai đường vào tranh cùng tài nguyên

**Given** cốc cuối còn một chiếc trong nguồn khả dụng dùng chung, **When** hai khách đặt mỗi người một chiếc từ hai danh mục khác nhau, **Then** không có nhánh cả hai cùng giữ hợp lệ chiếc đó; kết quả cho yêu cầu không được đáp ứng và khoản tiền liên quan phải được theo dõi rõ.

### AC6 — Gửi lại không sinh cam kết hoặc tiêu thụ trùng

**Given** yêu cầu R1 của An đã được tiếp nhận cho nội dung giỏ đã xác nhận, **When** An gửi lại R1 cùng nội dung qua đường vào khác, **Then** kết quả nối về giao dịch R1, không tạo thêm đơn, giữ thêm cốc, tiêu thụ thêm lượt mã hoặc thu thêm tiền. Cùng mã nhưng nội dung khác phải bị nhận diện xung đột, không âm thầm sửa cam kết.

### AC7 — Bỏ danh mục không đổi quyền hoàn lịch sử

**Given** đơn đã thu 606.000 và lưu phân bổ như ví dụ, **When** cốc bị bỏ khỏi Quà tặng rồi khách được chấp nhận trả một cốc, **Then** quyền hoàn của nhánh là 153.000 đồng. Không đổi sang giá hoặc chương trình hiện tại; giữ nguyên phần bình, cốc còn lại và phí theo chính sách.

### AC8 — Gỡ lối vào không xóa nghĩa vụ giao dịch

**Given** một đơn của CUP-WHITE còn kiện chưa giao hoặc khoản hoàn chưa rõ, **When** sản phẩm bị gỡ khỏi một danh mục, **Then** các nghĩa vụ đó vẫn tồn tại và có thể truy vết theo quyền phù hợp. Không đóng đơn, nhả hàng đã cam kết hay coi đã hoàn chỉ vì quan hệ trưng bày không còn.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa trong phân tích nghiệp vụ |
|---|---|---|
| Sao chép sản phẩm cho mỗi danh mục | Giá, tồn và lịch sử biến thể tách rời dù khách đang mua cùng mặt hàng | Giữ đối tượng chuẩn và quan hệ xuất hiện riêng; chỉ tách chào bán khi có khác biệt thương mại thật |
| Dùng tên danh mục làm bằng chứng duy nhất | Đổi tên hoặc hai nhóm trùng tên làm sai điều kiện ưu đãi | Dùng định danh và phạm vi nhóm; tên chỉ là nhãn cho người đọc |
| Gán sản phẩm vào chiến dịch rồi cho mọi màu hưởng | Biến thể không đủ điều kiện vẫn bị giảm hoặc khách bị bất ngờ ở chốt | Nêu rõ phạm vi sản phẩm/biến thể và thông tin giới hạn trên thẻ, trang và bản tính |
| Mỗi đường dẫn tới nhóm cha được tính một lần giảm | Một chương trình “A hoặc B” bị áp nhiều lần | Xét một chính sách trên đúng tập phần lượng; không đếm số đường đi làm số lần hưởng |
| Cộng tồn theo số danh mục | Bán vượt lượng thực tế, hai khách cùng được hứa chiếc cuối | Truy về nguồn tài nguyên chung và kiểm tra tổng giữ giữa mọi lối vào |
| Đặt quyền mua chỉ ở trang danh mục riêng | Khách mở từ nhóm khác có thể vượt điều kiện khách doanh nghiệp hoặc khu vực giao | Kiểm tra điều kiện trên chào bán và bối cảnh giao dịch, không chỉ ở đường dẫn khám phá |
| Hoàn theo ưu đãi của danh mục hiện tại | Đơn lịch sử bị tính lại sai tiền khi chiến dịch kết thúc | Lưu giá, chương trình, phân bổ và chính sách hậu mãi đã chốt theo dòng |
| Gỡ khỏi danh mục là xóa sản phẩm hoặc đóng đơn | Mất truy vết hàng đang giao và khoản hoàn đang xử lý | Tách trạng thái trưng bày khỏi khả năng bán mới và nghĩa vụ của đơn cũ |
| Dùng lối vào mới để coi lần gửi lại là ý định mua mới | Trùng đơn, giữ hoặc thu tiền | Nhận diện giao dịch theo mã yêu cầu và nội dung thuộc đúng chủ thể, không theo trang nguồn |

## Bài thực hành

### Bài 1 — Xếp nhóm mà không nhân bản tồn

Cửa hàng bán một biến thể bình B-500 ở “Bình nước”, “Đi học” và “Quà tặng”. Bình có cùng chào bán, cùng đơn vị một chiếc. Kho A có ba chiếc vật lý, đang giữ một chiếc; kho B có hai chiếc vật lý, cách ly một chiếc, không có giữ khác. Hai kho đều đáp ứng địa chỉ khách.

Hãy mô tả: (a) số quan hệ danh mục và số mặt hàng chuẩn; (b) lượng khả dụng có thể dùng để nhận đơn; (c) kết quả khi một người thêm một chiếc từ Đi học rồi một chiếc từ Quà tặng, với quy tắc cộng dòng tương đương; (d) vì sao cách tính “ba danh mục × khả dụng” không đúng.

### Bài 2 — Xét ưu đãi theo tập điều kiện

Một dòng có hai hộp trà, mỗi hộp 250.000 đồng. Dòng thuộc cả “Quà tặng” và “Đồ uống”. KM-A giảm 10% cho hàng thuộc **Quà tặng hoặc Đồ uống**; KM-B giảm 12% cho Quà tặng. Hai chương trình loại trừ nhau, chọn mức giảm lớn hơn. Sau giảm dòng, nếu tiền hàng đạt từ 400.000 đồng, mã giỏ giảm thêm 10% tiền hàng. Phí giao 20.000 đồng, không tham gia ngưỡng hay giảm. Hai hộp có điều kiện giá giống nhau.

Hãy tính tiền phải trả, phân bổ tiền thực trả cho một hộp và tiền hoàn khi trả một hộp đã được chấp nhận. Giả định không tính lại ưu đãi của hàng giữ lại, không hoàn phí giao trong nhánh này. Nêu kết quả sai nếu KM-A bị tính hai lần vì hai danh mục, không cần dùng kết quả sai đó để tính lại cả giỏ.

### Bài 3 — Thay đổi danh mục sau khi nhận đơn

Đơn O8 mua hai cốc cùng điều kiện, tiền hàng trước giảm 400.000 đồng; giảm theo danh mục 60.000 đồng, giảm giỏ đã phân bổ tiếp 34.000 đồng; phí giao 30.000 đồng. Đơn đã thu đủ, đã nhận đủ. Sau đó quản trị bỏ cốc khỏi Quà tặng; một cốc đủ điều kiện trả. R8 đã được tiếp nhận để hoàn đúng phần lượng đó, nhưng dịch vụ thanh toán chưa cho kết quả cuối. Khách mở lại từ Nhà bếp và gửi lại R8 cùng nội dung.

Hãy xác định số tiền được hoàn, trạng thái tiền nên thể hiện, những tác động không được phát sinh khi gửi lại và hai căn cứ cần giữ để xử lý đúng đơn lịch sử. Nếu khách gửi một yêu cầu khác mã cho chính chiếc đã dành cho R8, vì sao chỉ kiểm tra “đã hoàn thành hay chưa” vẫn chưa đủ?

### Bài 4 — Bàn giao nhiều đường kế thừa khi danh mục và hậu mãi cùng thay đổi

Cửa hàng Lá có nhóm cha “Đồ dùng” và nhóm con “Cốc”. Biến thể X bán theo chiếc, cùng chào bán, được gán trực tiếp vào cả hai nhóm; trang Đồ dùng tổng hợp cả nhóm con. X còn có quan hệ với “Quà tặng”. Mặt hàng Y không thuộc các nhóm này. Các dữ kiện sau hoàn toàn độc lập với cửa hàng Mộc:

- Giỏ gồm 2 X × 150.000 đồng và 1 Y × 200.000 đồng. Mỗi X trong dòng có cùng điều kiện giá.
- KM-LA giảm 20% cho X thuộc **Đồ dùng, kể cả nhóm con, hoặc Quà tặng**. Đây là một chính sách duy nhất, không phải ba khoản giảm. Y không đủ điều kiện.
- Sau KM-LA, nếu tiền hàng đạt từ 400.000 đồng, mã giỏ giảm thêm 10% tiền hàng; phân bổ theo tỷ lệ tiền hàng sau giảm dòng. Phí giao 20.000 đồng không tham gia ngưỡng hay giảm. Không có khoản phải cộng khác.
- Đơn O-L đã được chấp nhận theo các quan hệ trên, thu đủ và giao đủ. Sau đó quản trị bỏ X khỏi Quà tặng và gỡ quan hệ gán trực tiếp của X với Đồ dùng; X vẫn được gán vào Cốc và quy tắc bao gồm nhóm con vẫn có hiệu lực.
- Chính sách hậu mãi không tính lại ưu đãi của hàng giữ lại và không hoàn phí giao trong nhánh trả một X. R-L đã dành một X cho trả hàng và khởi tạo đúng khoản hoàn, chưa có kết quả hoàn cuối. Khách gửi yêu cầu S-L khác mã cho **chính phần lượng đã dành cho R-L**.

Hãy bàn giao: (a) bảng tiền trước giảm, giảm dòng, giảm giỏ, tổng đã thu và quyền hoàn một X; (b) kết quả hiển thị/đủ điều kiện của X sau hai thao tác gỡ quan hệ, kèm lý do; (c) bảng tiền và phần lượng tại lúc nhận S-L, không coi mã khác là quyền trả mới; (d) ba tiêu chí Given–When–Then kiểm chứng loại trùng qua cha–con, không giảm lặp và không hoàn chồng phần lượng. Nêu thêm kết quả nếu X bị gỡ khỏi cả Cốc trước một lần mua mới, nhưng giữ nguyên căn cứ của O-L.

<details>
<summary>Gợi ý đối chiếu các bài thực hành</summary>

**Bài 1:** Có ba quan hệ xếp nhóm cho một mặt hàng chuẩn B-500 trong phạm vi đề. Kho A khả dụng `3 − 1 = 2`, kho B khả dụng `2 − 1 = 1`, tổng **3 chiếc**. Hai lần thêm tương đương tạo một dòng hai chiếc theo chính sách giỏ của bài; chưa được kết luận đã giữ hai chiếc nếu chưa qua điểm giữ được xác định. Nhân ba danh mục thành chín chiếc là lặp cách trưng bày, không có nhập hàng hoặc nguồn cung mới để chứng minh lượng tăng.

**Bài 2:** Tiền trước giảm `2 × 250.000 = 500.000 đồng`. KM-A được xét một lần, tương đương 50.000; KM-B tương đương 60.000 và được chọn. Sau giảm dòng còn **440.000 đồng**, đạt ngưỡng 400.000. Giảm giỏ 44.000, tiền hàng thực trả **396.000 đồng**; cộng phí giao 20.000 thành **416.000 đồng**. Mỗi hộp thực trả 198.000 đồng. Trả một hộp được hoàn **198.000**, thu ròng còn **218.000 đồng** gồm hộp giữ lại 198.000 và phí 20.000. Nếu KM-A bị áp hai lần thì riêng bước giảm dòng đã sai: điều kiện “hoặc” chỉ chứng minh đủ điều kiện một lần, không tạo quyền giảm 20% (100.000 đồng) hoặc giảm nối tiếp hai lần 10% (95.000 đồng). Cả hai cách đều không phải kết quả được phép của KM-A.

**Bài 3:** Tiền hàng thực trả là `400.000 − 60.000 − 34.000 = 306.000`, mỗi cốc **153.000 đồng**. Tổng đã thu **336.000 đồng**. R8 có quyền hoàn 153.000 nhưng chưa đủ bằng chứng báo đã hoàn; phải theo dõi yêu cầu/giao dịch hoàn gốc. Gửi lại không tạo lần hoàn thứ hai, không tăng quyền trả, không chốt lại đơn hoặc giữ tồn mới. Cần giữ phân bổ giá/ưu đãi theo dòng lúc mua và chính sách hậu mãi áp dụng cho đơn; quan hệ Quà tặng hiện tại không thay chúng. Một yêu cầu khác mã vẫn có thể chồng lên cùng chiếc: phải tính phần lượng và tiền đang dành cho R8, không chỉ trừ các lần đã hoàn thành. Sau khi R8 thực sự hoàn tất, thu ròng là **183.000 đồng**, bằng cốc giữ lại 153.000 và phí giao 30.000.

**Bài 4:** Bản đối soát phải tách quan hệ khám phá hiện tại khỏi phân bổ đã chốt:

| Thành phần | Trước giảm | KM-LA | Sau giảm dòng | Giảm giỏ phân bổ | Tiền hàng thực trả |
|---|---:|---:|---:|---:|---:|
| 2 X | 300.000 | 60.000 | 240.000 | 24.000 | 216.000 |
| 1 Y | 200.000 | 0 | 200.000 | 20.000 | 180.000 |
| **Tổng tiền hàng** | **500.000** | **60.000** | **440.000** | **44.000** | **396.000** |

Tổng đã thu là **416.000 đồng** gồm 396.000 tiền hàng và 20.000 phí giao. Mỗi X thực trả **108.000 đồng**; quyền hoàn một X là 108.000. Không nhân KM-LA theo ba đường khớp vì chúng chỉ là nhiều bằng chứng cho một chính sách.

Sau khi gỡ hai quan hệ, X vẫn xuất hiện trong Cốc và được tổng hợp lên Đồ dùng, nên vẫn thỏa KM-LA qua nhóm con. Nó không còn xuất hiện nhờ quan hệ Quà tặng. Việc gỡ quan hệ trực tiếp khỏi cha không phải loại trừ khỏi mọi hậu duệ; nếu muốn chặn cả kết quả kế thừa phải có quy tắc loại trừ riêng, không tự suy ra.

| Phạm vi tại lúc nhận S-L | Kết quả có bằng chứng |
|---|---|
| Lượng X | 2 đã giao; 1 đang dành cho R-L; còn 1 chưa dành cho yêu cầu trả nào trong dữ kiện |
| Tiền đã hoàn thành | 0; chưa được trừ khoản hoàn chờ khỏi số thu ròng thực tế |
| Tiền đang dành để hoàn | 108.000 cho R-L; S-L không được tạo thêm khoản cho cùng phần lượng |
| Số thu ròng lúc này | 416.000; vẫn có nghĩa vụ hoàn đang mở 108.000 |
| Sau khi R-L hoàn thành, nếu không có phát sinh khác | Đã hoàn 108.000, thu ròng 308.000 = X giữ lại 108.000 + Y 180.000 + phí 20.000 |

S-L cần được nhận diện chồng phần lượng và liên kết/xử lý theo R-L, không mở một khoản hoàn độc lập. Điều này không được dùng để cấm khách yêu cầu trả chiếc X còn lại: yêu cầu hợp lệ cho phần lượng khác vẫn phải được xét riêng.

Ba tiêu chí nghiệm thu có thể dùng:

1. **Given** X có cả quan hệ trực tiếp với Đồ dùng và quan hệ qua Cốc, **When** tổng hợp trang Đồ dùng, **Then** cùng mặt hàng trong cùng cấu hình hiển thị chỉ xuất hiện một lần; gỡ quan hệ trực tiếp vẫn để lại đường hợp lệ qua Cốc.
2. **Given** X thỏa nhiều nhánh của KM-LA, **When** chốt O-L, **Then** giảm dòng đúng 60.000 đồng cho hai X, giảm giỏ đúng 44.000 đồng và tổng phải trả 416.000 đồng; không tăng giảm theo số đường khớp.
3. **Given** một X và 108.000 đồng đã được dành cho R-L đang xử lý, **When** S-L yêu cầu chính phần lượng đó bằng mã khác, **Then** không mở lần hoàn mới hoặc chiếm quyền trả của chiếc còn lại; chỉ báo đã hoàn khi giao dịch hoàn gốc có kết quả hợp lệ.

Nếu X bị gỡ khỏi Cốc nữa, trong phạm vi đề nó không còn đường hợp lệ tới các nhóm của KM-LA. Với giỏ mới vẫn mua 2 X và 1 Y, không có giảm dòng; tiền hàng 500.000 đạt ngưỡng 400.000, mã giỏ giảm 50.000, cộng phí giao 20.000 thành **470.000 đồng**. Khách phải thấy và chấp nhận bản tính mới. O-L vẫn giữ tổng gốc 416.000 và quyền hoàn 108.000 cho một X vì đây là giao dịch đã chốt, không phải giỏ mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số quan hệ danh mục không thể dùng làm số lượng mặt hàng hoặc số nguồn tồn?
2. Một nhóm cha hiển thị sản phẩm từ nhóm con có chứng minh ưu đãi của cha cũng áp dụng cho nhóm con không?
3. Khi cùng một sản phẩm xuất hiện trong danh mục chiến dịch, vì sao vẫn phải kiểm tra biến thể, chào bán và bối cảnh mua?
4. Gỡ một quan hệ danh mục trực tiếp có đồng nghĩa sản phẩm biến mất khỏi mọi trang tổng hợp và đơn cũ không?
5. Vì sao việc lưu “đủ điều kiện” chưa đủ để giải thích giá hoặc khoản hoàn của một dòng sau mua?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Quan hệ danh mục là nhiều vị trí của đối tượng chuẩn, không phải nhiều lần nhập hàng.** Muốn tính lượng có thể cam kết phải truy về biến thể, đơn vị bán và nguồn hàng thực; đếm số lối vào sẽ cộng lặp cùng tài nguyên.
2. **Không.** Kế thừa để khám phá và kế thừa điều kiện thương mại là hai quyết định riêng. Chính sách phải nêu có bao gồm hậu duệ hay chỉ quan hệ trực tiếp, nếu không cùng cách trưng bày có thể dẫn đến hai phép tính tiền trái nhau.
3. **Vì điều kiện nhìn thấy và quyền hưởng không cùng phạm vi.** Nhóm có thể nhận cả sản phẩm nhưng chương trình chỉ dành cho một màu, nhà bán hoặc kênh cụ thể. Kiểm tra ở dòng mua ngăn khách đi vòng từ trang khác hoặc bị tính giảm cho lựa chọn không đủ điều kiện.
4. **Không.** Sản phẩm có thể còn đường hợp lệ qua nhóm con, quy tắc khác hoặc danh mục khác. Đơn lịch sử còn nghĩa vụ giao và hậu mãi theo định danh gốc, không bị xóa bởi thay đổi tổ chức khám phá.
5. **Vì đủ điều kiện không chứng minh chương trình nào thực sự được chọn.** Cần giữ chính sách áp dụng, thứ tự/kết hợp, số tiền giảm và phân bổ theo phần lượng cùng điều kiện hậu mãi. Những dữ liệu đó giải thích tiền thực trả và ngăn hoàn theo chương trình hiện tại hoặc cộng lặp những chương trình đã bị loại.

</details>

## Checklist nghiệm thu

- [ ] Mỗi vị trí trong danh mục trỏ về đúng sản phẩm, biến thể hoặc chào bán chuẩn; không tạo bản sao bán hàng chỉ để có thêm lối vào.
- [ ] Nêu rõ phạm vi quan hệ theo kênh, nhóm khách và hiệu lực nếu các yếu tố đó làm thay đổi quyền mua hoặc ưu đãi.
- [ ] Phân biệt gán trực tiếp với xuất hiện qua nhóm con; loại trùng theo đối tượng hiển thị khi tổng hợp nhiều đường đi.
- [ ] Chốt riêng quy tắc kế thừa để hiển thị và quy tắc bao gồm hậu duệ trong điều kiện chương trình.
- [ ] Thông tin chiến dịch nêu rõ giới hạn biến thể/chào bán, không suy mọi lựa chọn được hưởng từ ảnh sản phẩm cha.
- [ ] Một chính sách chỉ được tính một lần trên đúng phần lượng dù thỏa nhiều danh mục; nhiều chính sách độc lập có quy tắc kết hợp và ưu tiên rõ.
- [ ] Bản tính tiền chứng minh ngưỡng, nền giảm, phân bổ và làm tròn; tổng các phần đúng bằng tổng giao dịch đã chấp nhận.
- [ ] Mọi lối vào tranh cùng nguồn tài nguyên; tiêu chí chiếc cuối và gửi lại không tạo giữ hàng, đơn hay thu tiền trùng.
- [ ] Đơn lịch sử giữ căn cứ giá và hậu mãi khi danh mục đổi; gỡ quan hệ không tự xóa nghĩa vụ giao hoặc hoàn đang mở.
- [ ] Hoàn một phần xét cả phần lượng/tiền đang xử lý, không chỉ phần đã hoàn tất; yêu cầu khác mã không được hoàn chồng cùng nghĩa vụ.

## 8. Ghi nhớ khi bàn giao quy tắc danh mục

Cho phép một sản phẩm xuất hiện nhiều nơi là bài toán nối **một đối tượng bán chuẩn** với nhiều ngữ cảnh khám phá. Nó không chỉ là thao tác chọn thêm một nhóm trong trang quản trị. Quy tắc cần đi được từ cách trưng bày tới biến thể khách chọn, điều kiện được mua, tập ưu đãi đủ điều kiện, tài nguyên dùng chung và quyền hậu mãi của từng phần lượng.

Một bản đặc tả tốt giải thích được cả ba kết quả: khách thấy cùng mặt hàng qua nhiều lối vào; hệ thống vẫn chỉ cam kết số hàng thực sự có; và đơn lịch sử vẫn có căn cứ tính đúng tiền hoàn sau khi cách xếp nhóm đã thay đổi. Nếu một thiết kế chỉ đúng khi khách luôn đi theo đúng một đường dẫn, nó chưa bảo vệ đầy đủ giao dịch thương mại điện tử.

## Tài liệu tham khảo

1. [commercetools — Products API](https://docs.commercetools.com/api/projects/products). Tra cứu quan hệ `categories`, các thao tác thêm/gỡ danh mục và thứ tự sản phẩm theo từng nhóm; dùng để đối chiếu một sản phẩm chuẩn có nhiều quan hệ thay vì nhân bản sản phẩm.
2. [commercetools — Categories API](https://docs.commercetools.com/api/projects/categories). Tra cứu định danh, `parent`, `ancestors` và thứ tự trong cây danh mục; dùng để phân tích đường kế thừa và phạm vi điều hướng, không suy chính sách ưu đãi từ cấu trúc cây.
3. [Shopify Help Center — Managing collection sources and conditions](https://help.shopify.com/en/manual/products/collections/manage-sources). Tra cứu việc thay đổi nguồn, điều kiện sản phẩm/biến thể và gỡ phần tử khỏi bộ sưu tập; đối chiếu sự khác nhau giữa gỡ quan hệ trưng bày với xóa đối tượng bán. Các cơ chế nền tảng là ví dụ tham khảo, không thay thế chính sách giả định của bài.
