# Ghi thành phần từng kiện để hỗ trợ giao thiếu và đổi trả

> **Trọng tâm:** Ghi thành phần từng kiện theo dòng đơn, đơn vị tính và phiên bản để truy được hàng khi giao thiếu, gửi bù hoặc đổi trả. **Nguyên tắc cốt lõi:** Tách bản khai đóng, kết quả giao nhận, kiểm nhận hoàn và nghĩa vụ với khách; mọi điều chỉnh phải giữ được lịch sử cùng phạm vi bằng chứng, không làm phát sinh hàng hoặc khoản thu trùng.

## Mục tiêu học tập

1. Phân biệt bản khai thành phần kiện với bằng chứng giao nguyên kiện và kết quả kiểm nhận từng dòng hàng.
2. Thiết kế bản ghi liên kết dòng đơn–kiện–phiên bản–lần bàn giao để truy vết khi mở, tách hoặc đóng lại kiện.
3. Đối chiếu số lượng khai đóng, thực tế được xác minh, gửi bù và nhận hoàn mà không cộng trùng các phiên bản.
4. Xác định điều kiện xử lý thiếu, trả hàng và COD theo từng nghĩa vụ, bao gồm giới hạn gửi bù hoặc hoàn tiền.
5. Viết tiêu chí nghiệm thu cho quét trùng, dữ liệu đến sai thứ tự và xung đột thành phần sau khi kết nối lại.

## Tại sao biết số kiện vẫn chưa đủ?

Một đơn hàng có ba kiện, cả ba đều có quét giao thành công và đã thu đủ tiền COD. Khách vẫn có thể báo thiếu một sản phẩm. Nếu hệ thống chỉ biết “đơn có ba kiện”, bộ phận chăm sóc khách hàng không biết sản phẩm bị báo thiếu nằm ở kiện nào, kho nào đóng gói, ai xác nhận số lượng và cần gửi bù hay hoàn tiền bao nhiêu.

**Thành phần kiện** là bản ghi cho biết một kiện được dự kiến chứa gì, đã được xác nhận đóng gì và các thay đổi nội dung sau đó. Bản ghi này nối dữ liệu thương mại của đơn hàng với vật thể được kho, đơn vị vận chuyển và người nhận bàn giao. Nó không tự biến lời khai khi đóng gói thành bằng chứng tuyệt đối về hàng người nhận thực tế nhận được.

Bài học tập trung vào nghiệp vụ logistics với hàng hóa thông thường, không nguy hiểm. Mục tiêu là thiết kế được bản ghi thành phần kiện đủ để:

- Kho xác nhận số lượng vào từng kiện và biết phần đơn hàng còn chưa đóng.
- Giao nhận xác định kiện được giao, bị từ chối hoặc quay về, không đánh đồng các kết quả này với từng dòng hàng.
- Khiếu nại thiếu hàng chỉ ra đúng dòng đơn, đúng kiện và đúng bằng chứng cần đối chiếu.
- Đổi trả, gửi bù và hoàn tiền có liên kết nguồn gốc, không tạo thêm hàng được hưởng hoặc thu tiền hai lần.
- Nhật ký quét mã, bằng chứng giao hàng và bảng kê COD vẫn đối soát được khi có quét trùng, cập nhật muộn hoặc mất kết nối.

Các trạng thái và quy tắc trong bài là một thiết kế nghiệp vụ minh họa. Doanh nghiệp cần chốt chính sách đồng kiểm, giao từng phần, đổi trả và COD với các bên liên quan trước khi áp dụng.

## 1. Đặt đúng đối tượng trước khi ghi thành phần

### 1.1. Năm đối tượng không được dùng thay nhau

| Đối tượng | Câu hỏi được trả lời | Không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Đơn hàng | Người mua đặt những dòng hàng nào, số lượng và điều kiện thương mại gì? | Tất cả hàng đã nằm chung một kiện hoặc đã giao đủ |
| Dòng đơn hàng | Nghĩa vụ đáp ứng thuộc sản phẩm, biến thể và số lượng nào? | Hai dòng cùng SKU luôn có cùng giá, chủ hàng hoặc điều kiện đổi trả |
| Kiện hàng | Đơn vị vật lý nào đang được đóng, niêm phong và bàn giao? | Nội dung luôn đúng bằng kế hoạch ban đầu |
| Vận đơn | Đơn vị vận chuyển quản lý yêu cầu chuyên chở và các mã kiện bằng hồ sơ nào? | Một vận đơn luôn chỉ có một kiện |
| Lần giao | Lần tác nghiệp nào đã đến địa điểm giao và thu được kết quả gì? | Mọi lần giao đều là một giao dịch bán mới hoặc một khoản COD mới |

Quan hệ một vận đơn có một hay nhiều kiện phụ thuộc cách tích hợp với đơn vị vận chuyển. Hệ thống nội bộ nên có mã kiện ổn định, sau đó ánh xạ mã này với mã vận đơn và mã kiện của đối tác. Không dùng số thứ tự “kiện 1/3” làm khóa duy nhất vì số tổng có thể thay đổi khi tách lại kiện.

Một SKU cũng không đủ làm khóa dòng thành phần. Ví dụ cùng là sổ tay A5 nhưng dòng thứ nhất là hàng mua, dòng thứ hai là quà tặng; hoặc chúng thuộc hai chủ hàng khác nhau. Liên kết chỉ bằng SKU có thể khiến kho trả đúng sản phẩm nhưng hoàn sai tiền hoặc trả tồn cho sai chủ.

### 1.2. Bốn lớp sự thật phải tách riêng

| Lớp dữ liệu | Nội dung | Người hoặc hoạt động xác nhận |
|---|---|---|
| Dự kiến đóng | Hàng sẽ được phân bổ vào kiện | Lập kế hoạch chia kiện, nhân viên kho |
| Xác nhận đóng | Nhân viên khai báo đã đặt những hàng nào vào kiện ở phiên bản chốt | Trạm đóng gói, người kiểm tra theo quy trình |
| Kết quả giao nhận | Người nhận chấp nhận kiện hoặc chấp nhận các dòng hàng trong phạm vi được đồng kiểm | Nhân viên giao, người nhận, bằng chứng giao |
| Kết quả kiểm nhận hoàn | Hàng hoàn thực tế có gì và tình trạng ra sao | Điểm nhận hoàn, nhân viên kiểm nhận |

Không đồng bộ bốn lớp thành một cột `quantity`. Nếu khách báo thiếu, số lượng xác nhận đóng không bị tự động giảm theo lời báo. Nếu kho nhận một kiện hoàn, số lượng thực nhận cũng không được tự động bằng số lượng mà người mua khai trên yêu cầu trả.

Ví dụ “kiện đã giao, người nhận ký nhận” và “một sản phẩm trong kiện đang bị khiếu nại thiếu” có thể cùng đúng ở cùng thời điểm. Hai thông tin này phản ánh hai phạm vi xác nhận khác nhau, không phải trạng thái mâu thuẫn bắt buộc phải ghi đè nhau.

## 2. Thiết kế bản ghi thành phần kiện

### 2.1. Phần đầu kiện

Một hồ sơ kiện cần tối thiểu các nhóm thông tin sau:

| Nhóm | Trường nghiệp vụ tiêu biểu | Tác dụng khi xử lý thiếu và trả |
|---|---|---|
| Định danh | Mã kiện nội bộ; mã đối tác nếu có | Tìm đúng vật thể dù đổi nhãn đối tác |
| Nguồn và quyền quản lý | Kho đóng, chủ hàng, đơn hoặc tập dòng đơn liên quan | Xác định đơn vị chịu trách nhiệm và nơi ghi nhận tồn |
| Phiên bản | Số phiên bản thành phần, trạng thái nháp/chốt/thay thế | Biết bản nào có hiệu lực tại từng lần bàn giao |
| Xác nhận | Người đóng, người kiểm tra nếu có, thời điểm xác nhận | Truy nguyên thao tác, không dùng tài khoản chung để quy trách nhiệm cá nhân |
| Niêm phong và quan sát | Mã niêm phong nếu áp dụng, khối lượng đo, ảnh phù hợp | Có thêm căn cứ đối chiếu, không thay thế kiểm đếm |
| Liên kết vận chuyển | Vận đơn, lần bàn giao, lần giao | Nối nội dung với các chặng mà kiện thực sự đi qua |
| Quan hệ thay đổi | Kiện nguồn, kiện đích, lý do mở hoặc tách lại | Tránh mất dấu hàng khi đóng lại |

Khối lượng cần kèm đơn vị, thời điểm đo và điểm đo. Chênh lệch khối lượng có thể gợi ý thiếu hàng hoặc thay đổi bao bì, nhưng không tự chỉ ra SKU nào thiếu. Quy tắc dung sai phải được xác định theo hàng và quy trình cân của đơn vị, không áp một con số tùy ý cho mọi kiện.

### 2.2. Dòng thành phần

Một dòng thành phần nên diễn đạt được: **một phần số lượng của một dòng đơn đang thuộc kiện nào, ở phiên bản nào, theo đơn vị nào**.

| Trường | Quy tắc cần chốt |
|---|---|
| Mã dòng thành phần | Duy nhất trong phạm vi đã công bố; không tái sử dụng khi xóa rồi thêm lại |
| Mã kiện và phiên bản | Mỗi dòng thuộc đúng một phiên bản thành phần |
| Mã đơn, mã dòng đơn | Bắt buộc truy ngược đến nghĩa vụ đáp ứng gốc |
| SKU và biến thể | Không gộp khác màu, khác cỡ hoặc khác quy cách chỉ vì tên gần giống |
| Số lượng và đơn vị | Quy định rõ chiếc, bộ, hộp; số lượng phải lớn hơn không |
| Số lượng quy đổi | Chỉ dùng khi có quy cách chuyển đổi đã được xác nhận và lưu cùng giao dịch |
| Lô hoặc serial | Có khi vận hành cần kiểm soát theo lô hoặc từng đơn vị; không bắt buộc cho mọi hàng |
| Tình trạng lúc đóng | Hàng nguyên, hàng thay thế hoặc thông tin cần thiết theo chính sách |
| Nguồn đáp ứng | Xuất lần đầu, gửi bù thiếu, đổi hàng; kèm hồ sơ nguồn khi không phải xuất lần đầu |
| Bằng chứng xác nhận | Liên kết sự kiện kiểm đếm hoặc bằng chứng có quyền truy cập phù hợp |

Nếu một hộp có sáu chiếc, ghi “1 hộp” mà hệ thống trả hàng lại hiểu là “1 chiếc” sẽ làm sai tồn và tiền. Chọn đơn vị cơ sở để đối chiếu và giữ quy cách đóng gói của giao dịch. Khi quy cách SKU thay đổi về sau, không tính lại các giao dịch cũ theo quy cách mới.

Nếu hàng quản lý serial, danh sách serial phải phù hợp số lượng và không được xuất hiện đồng thời trong hai phân bổ đang có hiệu lực. Với hàng không quản lý serial, kiểm soát theo số lượng và các chiều cần thiết, không tự sinh định danh giả cho từng sản phẩm để tạo cảm giác chính xác.

### 2.3. Dữ liệu hàng hóa và tiền không phải một bảng duy nhất

Thành phần kiện trả lời hàng ở đâu. Phân bổ giá, giảm giá, phí và COD trả lời nghĩa vụ tài chính nào đi cùng hàng và dịch vụ. Hai nhóm cần liên kết nhưng không suy ra máy móc từ nhau.

Ví dụ giá niêm yết của một sản phẩm là 50.000 đồng, sau khuyến mại giá thanh toán có thể là 40.000 đồng. Khi trả một sản phẩm, số tiền hoàn không nhất thiết bằng giá niêm yết. Quy tắc hoàn ưu đãi và phí phải được chính sách thương mại quyết định, không để nhân viên kho tự tính từ số lượng quét.

Bản ghi thành phần nên giữ liên kết đến dòng nghĩa vụ tài chính có hiệu lực. Không sao chép một con số COD tổng vào tất cả kiện rồi cho phép mỗi kiện thu lại toàn bộ số tiền đó.

## 3. Chốt, sửa và tách lại kiện mà không mất lịch sử

### 3.1. Bản nháp có thể sửa; bản đã bàn giao phải có dấu vết thay đổi

Khi kiện còn ở bàn đóng gói, nhân viên có thể sửa bản nháp trong phạm vi quyền hạn. Trước khi chốt, hệ thống kiểm tra:

1. Dòng đơn còn nghĩa vụ cần đáp ứng và có nguồn hàng hợp lệ.
2. Tổng phân bổ có hiệu lực không vượt số lượng được phép đáp ứng, kể cả phần đang nằm trong kiện khác.
3. Đơn vị tính, biến thể, lô hoặc serial không mâu thuẫn.
4. Không có thao tác song song đang giữ cùng phần hàng mà chưa kết thúc.
5. Kế hoạch chia kiện và khoản thu gắn với kiện đáp ứng chính sách đã chốt.

Sau khi chốt, thay đổi phải có lý do và người chịu trách nhiệm. Sau khi bàn giao cho vận chuyển, không sửa âm thầm thành phần cũ để làm cho khiếu nại “khớp số”. Một lịch sử đã bàn giao phải tiếp tục cho biết lúc đó các bên đã dựa vào bản khai nào.

Có hai loại thay đổi khác nhau:

- **Di chuyển vật lý:** mở kiện, lấy hàng ra, chuyển sang kiện khác rồi đóng lại. Cần chứng cứ và các lần bàn giao có liên quan.
- **Điều chỉnh thông tin:** phát hiện bản khai trước đó sai dù hàng vật lý không vừa được di chuyển. Cần giữ bản khai gốc, hồ sơ xác minh và kết quả điều chỉnh, không giả tạo một lần xuất hoặc nhập kho mới.

Một sự kiện “chỉnh dữ liệu” không đủ để chứng minh hàng đã được chuyển thực tế. Ngược lại, hàng đã chuyển giữa hai kiện mà chỉ sửa nhãn ngoài sẽ khiến lịch sử nội dung không còn dùng được.

### 3.2. Giao dịch chuyển thành phần phải có hai vế

Giả sử kiện K1 đã có 3 sổ tay, trước bàn giao cần chuyển 1 sổ sang kiện K2. Thao tác nghiệp vụ phải thể hiện cùng một giao dịch:

```text
Mã thay đổi: MOVE-017
Nguồn: K1, phiên bản 1, dòng đơn L1, giảm 1 chiếc
Đích: K2, phiên bản 1, dòng đơn L1, tăng 1 chiếc
Lý do: tách lại theo giới hạn đóng gói đã duyệt
Kết quả: K1 phiên bản 2 còn 2 chiếc; K2 phiên bản 2 có thêm 1 chiếc
Điều kiện: cả hai vế được xác nhận hoặc không vế nào được chốt
```

Tổng hàng không tăng lên vì tạo thêm kiện. Nếu một vế cập nhật thành công còn vế kia thất bại, nhân viên phải thấy giao dịch đang chờ xử lý và không được bàn giao các kiện liên quan như thể đã hoàn tất. Đây là yêu cầu vận hành; cách triển khai kỹ thuật phải bảo đảm không xuất trùng hoặc thất lạc phân bổ.

Khi đổi mã nhãn nhưng vẫn giữ nguyên vật thể và nội dung, lưu ánh xạ nhãn cũ–mới. Khi một kiện bị hủy rồi tạo hai kiện mới, lưu quan hệ nguồn–đích và kết thúc hiệu lực của kiện nguồn. Không để cả kiện nguồn lẫn kiện đích đều xuất hiện như đang chứa toàn bộ hàng.

### 3.3. Đối chiếu số lượng theo mục đích

Không dùng một phép cộng duy nhất cho mọi báo cáo. Cần ít nhất ba góc nhìn:

- **Phân bổ hiện hành:** tại thời điểm đang xét, bao nhiêu hàng của dòng đơn nằm trong các kiện còn hiệu lực? Dùng để chống đóng trùng.
- **Luồng vật lý:** thực tế đã xuất, giao, thu hồi, nhận hoàn và gửi lại bao nhiêu? Dùng để truy hàng và đối soát tồn.
- **Nghĩa vụ đáp ứng:** phần nào đã được khách chấp nhận, phần nào được duyệt trả để hoàn tiền, phần nào còn phải gửi bù? Dùng để biết còn nợ khách điều gì.

Hàng hoàn đã nhận không tự động làm đơn gốc “chưa giao”. Hàng gửi bù là một luồng vật lý mới nhưng không nhất thiết là một nghĩa vụ thu tiền mới. Khi hiển thị một chỉ số “còn thiếu”, phải nêu đó là thiếu so với phân bổ, thiếu trong kiện hay còn thiếu nghĩa vụ với khách.

## 4. Gắn thành phần với từng điểm bàn giao

Bản thành phần có ích nhất khi xác định được **phiên bản nào đi cùng lần bàn giao nào**.

| Điểm tác nghiệp | Dữ liệu cần giữ | Kết luận được phép |
|---|---|---|
| Hoàn tất đóng gói | Kiện, phiên bản, dòng hàng, người xác nhận | Kho đã xác nhận bản khai nội dung này |
| Bàn giao khỏi kho | Kiện, phiên bản chốt, bên giao/nhận, thời điểm, quan sát niêm phong | Quyền giữ kiện đã chuyển theo biên nhận |
| Trung chuyển | Mã kiện, điểm quét, người hoặc thiết bị ghi nhận, bất thường | Kiện được ghi nhận tại điểm quét; không có nghĩa đã kiểm đếm lại ruột kiện |
| Giao người nhận | Lần giao, kiện, phạm vi ký nhận, kết quả, khoản tiền thực thu | Kết quả đúng với phạm vi mà bằng chứng chứng minh |
| Nhận hàng hoàn | Kiện hoàn, hồ sơ trả, số lượng thực đếm, tình trạng | Điểm nhận hoàn đã tiếp nhận số hàng được kiểm nhận |

Bằng chứng giao hàng cần nói rõ phạm vi. Chữ ký nhận nguyên kiện không niêm yết từng sản phẩm khác với biên bản đồng kiểm từng dòng. Hình ảnh cửa nhà không chứng minh bên trong có đủ sáu chiếc. Nếu dịch vụ không cho đồng kiểm, hệ thống không nên buộc nhân viên giao xác nhận một danh sách sản phẩm mà họ không được kiểm tra.

Nhật ký quét cần phân biệt quét kiện với quét từng sản phẩm. Một lần quét mã kiện không tương đương với quét đủ tất cả dòng trong manifest. Việc nhân bản số lượng sản phẩm từ sự kiện quét kiện thành các sự kiện “đã kiểm từng món” sẽ tạo chứng cứ sai.

### Sơ đồ: từ thành phần đã chốt đến giải quyết nghĩa vụ

```mermaid
flowchart TD
    A["Dòng đơn và phần hàng được phép đáp ứng"] --> B["Lập thành phần kiện nháp"]
    B --> C{"Kiểm tra phân bổ và phiên bản đạt?"}
    C -->|Không| D["Chặn chốt và xử lý xung đột"]
    D --> B
    C -->|Có| E["Chốt thành phần và bàn giao theo phiên bản"]
    E --> F["Ghi nhận kết quả từng lần giao và COD riêng"]
    F --> G{"Có phản ánh thiếu hoặc yêu cầu trả?"}
    G -->|Không| H["Đối soát và kết thúc nghĩa vụ đủ điều kiện"]
    G -->|Báo thiếu| I["Đối chiếu bản khai, bàn giao và phạm vi POD"]
    I --> J{"Đã đủ căn cứ và được duyệt?"}
    J -->|Chưa| K["Giữ hồ sơ mở, giao người xác minh"]
    K --> I
    J -->|Có| L["Gửi bù hoặc hoàn theo giới hạn được duyệt"]
    L --> H
    G -->|Yêu cầu trả| M["Duyệt trả và nhận kiện hoàn mới"]
    M --> N["Kiểm đếm thực nhận và xử lý sai lệch"]
    N --> O["Thực hiện quyết định hàng và tiền được duyệt"]
    O --> H
```

Mỗi nhánh dùng cùng liên kết đến dòng đơn gốc nhưng có hồ sơ tác nghiệp riêng. Nhánh báo thiếu không tự biến thành trả hàng; nhánh trả hàng không được dùng trạng thái “đã nhận kiện” để đi tắt qua kiểm đếm. Ô kết thúc đòi hỏi bằng chứng thực hiện và đối soát phù hợp, không phải chỉ tạo lệnh.

## 5. Xử lý báo thiếu theo dòng thành phần

### 5.1. Từ phản ánh đến kết luận

Quy trình xử lý một phản ánh thiếu hàng nên đi qua các bước sau:

1. **Khoanh phạm vi:** xác định đơn, dòng hàng, số lượng báo thiếu, kiện được cho là liên quan và lần giao. Nếu khách không biết mã kiện, hỗ trợ tra theo các kiện của dòng đơn; không buộc khách đoán.
2. **Ghi nhận nguyên trạng:** lưu mô tả và bằng chứng được cung cấp theo chính sách. Không đổi ngay số lượng đã đóng, số lượng đã giao hoặc trạng thái thu tiền.
3. **Đối chiếu:** xem bản khai có hiệu lực lúc xuất kho, sự kiện mở/tách lại kiện, bàn giao, quan sát niêm phong và phạm vi POD.
4. **Phân loại kết quả:** xác nhận thiếu, không xác nhận thiếu hoặc chưa đủ căn cứ. Cần phân biệt “chưa đủ căn cứ” với kết luận người mua báo sai.
5. **Ra quyết định xử lý:** gửi bù, hoàn tiền, tiếp tục điều tra hoặc giải pháp khác theo thẩm quyền. Gắn số lượng và trách nhiệm vào từng dòng.
6. **Đóng phần việc:** chỉ kết thúc khi hành động đã thực hiện và nghĩa vụ liên quan được đối soát, không chỉ vì đã tạo yêu cầu gửi bù.

Một dòng đơn có thể nằm trong nhiều kiện. Giao thiếu toàn bộ K2 khác với K2 đã giao nhưng thiếu một sản phẩm bên trong. Trường hợp thứ nhất ưu tiên lần theo vật thể K2. Trường hợp thứ hai cần đối chiếu nội dung và những thời điểm kiện có thể được mở hoặc khai sai. Không chuyển mọi khiếu nại thiếu hàng thành “mất kiện”.

### 5.2. Một bảng quyết định tối thiểu

| Quan sát | Dữ liệu chưa thể kết luận | Hành động nghiệp vụ phù hợp |
|---|---|---|
| Một kiện chưa giao, kiện khác đã giao | Không tự khẳng định dòng nào khách còn thiếu nếu không có thành phần từng kiện | Xác định hàng thuộc kiện chưa giao, tiếp tục hành trình hoặc xử lý thất lạc theo chính sách |
| Kiện có POD nguyên kiện, khách báo thiếu một món | POD không tự bác bỏ hoặc xác nhận thiếu món | Mở hồ sơ theo dòng, đối chiếu bằng chứng đóng và bàn giao |
| Kho từng tách lại kiện nhưng thiếu vế chuyển đích | Không biết hàng đang thực sự ở đâu | Chặn bàn giao liên quan khi còn trong quyền kiểm soát, kiểm đếm và xử lý ngoại lệ |
| Xác nhận đóng ghi 3, bằng chứng được thẩm định xác định chỉ đóng 2 | Không được âm thầm sửa bản cũ thành 2 | Lưu kết luận điều tra, điều chỉnh có dấu vết và ghi nghĩa vụ bù/hoàn 1 |
| Khách báo thiếu nhưng dữ liệu chưa đủ | Chưa thể quy trách nhiệm cho kho, vận chuyển hay khách | Giữ hồ sơ mở, có người xử lý và hạn xử lý theo chính sách |

Bản ghi xác nhận đóng không phải kết luận trách nhiệm cuối cùng. Trách nhiệm thiếu hàng có thể liên quan đóng sai, thất thoát trong vận chuyển hoặc phạm vi chứng cứ chưa đủ. Thiết kế dữ liệu phải cho phép điều tra, không mặc định bên nào sai chỉ dựa trên bên nhập dữ liệu sau cùng.

### 5.3. Giữ giới hạn số lượng được giải quyết

Với mỗi phần thiếu đã xác nhận, theo dõi số lượng được duyệt gửi bù và số lượng được duyệt hoàn tiền. Một sản phẩm không được đồng thời hoàn tiền đủ và gửi bù miễn phí, trừ khi có quyết định ngoại lệ rõ ràng.

Nếu một hồ sơ đã tạo kiện gửi bù nhưng kiện chưa đến tay khách, phần thiếu vẫn chưa được hoàn thành bằng hàng. Nếu kiện gửi bù thất bại rồi quay về, không tạo hồ sơ thiếu mới không liên quan; tiếp tục giải quyết nghĩa vụ cũ và giữ các lần thực hiện trước đó.

## 6. Trả hàng và đổi hàng: dự kiến không phải thực nhận

### 6.1. Hồ sơ trả phải nối được đến phần hàng đã giao

Một yêu cầu trả cần chỉ ra dòng đơn gốc, số lượng yêu cầu, lý do và quyết định xử lý. Liên kết đến kiện gốc giúp truy vết nhưng không được yêu cầu hàng luôn quay về trong đúng vỏ kiện ban đầu. Người mua có thể gom hàng vào một bao bì hoàn mới theo chính sách được cho phép.

Vì thế cần hai mã khác nhau khi phù hợp: mã kiện xuất ban đầu và mã kiện hoàn thực tế. Bảng liên kết có thể là nhiều–nhiều: một kiện hoàn chứa hàng từ hai kiện xuất, hoặc hàng của một kiện xuất được trả qua hai đợt. Quyền trả và số lượng phải kiểm theo dòng hàng gốc, không theo việc có bao nhiêu mã kiện hoàn.

| Mốc | Câu hỏi | Điều không được làm |
|---|---|---|
| Khách yêu cầu trả | Khách muốn trả món nào, bao nhiêu? | Tự cộng hàng vào tồn khả dụng |
| Yêu cầu được duyệt | Doanh nghiệp cho phép thu hồi phần nào? | Coi tất cả hàng đã về kho |
| Nhân viên nhận kiện hoàn | Đã nhận vật thể nào từ ai? | Mặc định bên trong đúng toàn bộ khai báo |
| Kiểm nhận hoàn | Thực tế đếm được gì, tình trạng thế nào? | Gộp hàng sai SKU với hàng đúng chỉ vì cùng tổng số lượng |
| Quyết định sau kiểm | Hoàn tiền, đổi hàng, cách ly, trả lại khách hoặc xử lý khác? | Tự đưa hàng hư hỏng vào tồn bán được |

Nếu yêu cầu trả một bìa hồ sơ nhưng kho nhận một sổ tay, lưu cả **kỳ vọng** và **thực nhận**, kèm sai lệch. Không sửa yêu cầu trả thành “trả sổ tay” để xóa sai lệch. Hàng nhận thừa hoặc không rõ nguồn phải nằm trong quy trình ngoại lệ có người phụ trách.

### 6.2. Đổi hàng có hai nhánh độc lập nhưng liên kết

Đổi hàng thường gồm thu hồi hàng cũ và xuất hàng thay thế. Chính sách quyết định được gửi trước hay phải chờ kiểm nhận; hệ thống không nên mặc định một cách duy nhất.

Nếu được gửi trước, bản ghi cần thể hiện nghĩa vụ thu hồi còn mở. Nếu chờ kiểm nhận, điều kiện mở lệnh xuất thay thế phải dựa vào kết quả được duyệt, không chỉ dựa vào việc mã vận đơn hoàn đã được tạo.

Hàng thay thế phải mang loại nguồn đáp ứng “đổi hàng” hoặc “gửi bù” và tham chiếu đến hồ sơ gốc. Kho vẫn lập thành phần kiện mới vì đó là một vật thể mới. Không đưa hàng thay thế vào thành phần kiện cũ đã giao để làm lịch sử trông như chưa từng có đổi trả.

### 6.3. COD, hoàn tiền và thu chênh lệch

Khoản COD đã thu và đối soát của chuyến giao gốc là một sự kiện tài chính đã xảy ra. Một khoản hoàn tiền phát sinh sau đó là giao dịch khác, có người duyệt, người thực hiện và kết quả đối soát riêng.

Nếu cho phép trừ tiền hoàn vào COD của một giao dịch khác, phải có chính sách và liên kết bù trừ minh bạch; không tự làm vì thuận tiện. Nếu đổi sang mặt hàng có chênh lệch giá, cần khoản thu hoặc hoàn chênh lệch được duyệt. Không suy ra khoản cần thu chỉ từ số lượng món trong kiện đổi.

## 7. Sản phẩm mẫu: ba kiện, một thiếu hàng, một trả hàng

### 7.1. Dữ kiện và chính sách giả định

Đây là tình huống học tập độc lập, tất cả mã và số tiền đều là ví dụ. Đơn DH-720 gồm hàng thông thường:

| Dòng đơn | Hàng | Đặt mua | Đơn giá thanh toán | Thành tiền |
|---|---|---:|---:|---:|
| L1 | Sổ tay | 6 chiếc | 30.000 đồng | 180.000 đồng |
| L2 | Bút | 4 chiếc | 10.000 đồng | 40.000 đồng |
| L3 | Bìa hồ sơ | 2 chiếc | 40.000 đồng | 80.000 đồng |
| **Tổng** | | **12 chiếc** | | **300.000 đồng** |

Giả định không có phí, khuyến mại, thuế hoặc chênh lệch phải phân bổ trong ví dụ. Được thu COD theo từng kiện bằng phân bổ đã chốt. Giao nguyên kiện không đồng kiểm ruột kiện tại cửa. Doanh nghiệp cho phép nhận phản ánh thiếu sau giao và cho phép trả một bìa hồ sơ theo chính sách giả định.

Bản khai đóng đã chốt cho ba kiện như sau:

| Kiện | L1: sổ tay | L2: bút | L3: bìa hồ sơ | COD dự kiến |
|---|---:|---:|---:|---:|
| K1 | 3 | 2 | 0 | 110.000 đồng |
| K2 | 3 | 2 | 0 | 110.000 đồng |
| K3 | 0 | 0 | 2 | 80.000 đồng |
| **Tổng theo bản khai** | **6** | **4** | **2** | **300.000 đồng** |

Mỗi kiện có mã nội bộ và liên kết vận đơn. Ba lần giao thành công có bằng chứng nhận nguyên kiện, không có biên bản kiểm từng món. Nhật ký thu tiền xác nhận 110.000 + 110.000 + 80.000 = 300.000 đồng. Chỉ sau khi đối soát bảng kê và tiền nộp mới xác nhận nghĩa vụ COD của người giao đã hoàn tất; POD không thay bảng kê tiền.

### 7.2. Khách báo K2 thiếu một sổ tay

Khách báo K1 đủ, K3 đủ nhưng K2 chỉ có hai sổ tay và hai bút. Lập hồ sơ TN-01 cho L1, báo thiếu 1 chiếc, liên quan K2. Kết quả giao nguyên kiện của K2 vẫn được giữ, đồng thời K2 có cờ nội dung đang tranh chấp.

Trong tình huống này, người có thẩm quyền đã đối chiếu được bằng chứng kiểm đếm tại trạm đóng: K2 thực tế chỉ được cho vào hai sổ tay và hai bút. Bản khai ba sổ là sai. Giả định bằng chứng đã được thẩm định đủ để kết luận cho riêng tình huống; không rút ra quy tắc rằng một ảnh hoặc một số cân bất kỳ luôn đủ chứng minh thiếu hàng.

Hệ thống cần lưu ba thông tin cùng tồn tại:

| Góc nhìn | Giá trị cho K2, dòng L1 |
|---|---:|
| Bản khai được chốt và dùng lúc bàn giao | 3 sổ tay |
| Kết quả xác minh thực tế đóng sau điều tra | 2 sổ tay |
| Thiếu đã xác nhận thuộc nghĩa vụ với khách | 1 sổ tay |

Không tạo một giao dịch “lấy 1 sổ ra khỏi K2” ở thời điểm điều tra, vì không có ai vừa lấy ra. Đây là điều chỉnh thông tin theo bằng chứng, kèm xử lý sai lệch kho. Phần sổ chưa xuất thực tế phải được kiểm đếm và đối soát tồn tại kho; không tự động tăng tồn bán được chỉ vì hồ sơ khiếu nại được duyệt.

Doanh nghiệp duyệt gửi bù 1 sổ theo TN-01. Kiện K4 có thành phần L1 × 1, nguồn “gửi bù thiếu TN-01”, COD bằng 0. Khách đã thanh toán phần hàng đó trong 300.000 đồng ban đầu. Kho chỉ được xuất bù một lần trong giới hạn đã duyệt.

Khi K4 mới được tạo, TN-01 chưa hoàn tất. Sau khi K4 giao và có xác nhận phù hợp, nghĩa vụ gửi bù một sổ mới kết thúc. Tổng số sổ thực tế đã xuất đến khách qua các lần là 3 + 2 + 1 = 6, không phải 3 + 3 + 1 = 7. Báo cáo phải nêu rõ số 3 ở bản khai gốc K2 đã được xác minh lại; không cộng cả bản gốc lẫn bản điều chỉnh như hai luồng hàng.

### 7.3. Khách trả một bìa hồ sơ từ K3

Đây là yêu cầu riêng TR-01, không phải phần thiếu của TN-01. Khách được duyệt trả một bìa hồ sơ để hoàn 40.000 đồng. Kiện hoàn H1 tham chiếu K3 và L3, kỳ vọng 1 chiếc. Điểm nhận hoàn đếm thực tế đúng 1 bìa hồ sơ và ghi tình trạng đủ điều kiện nhập lại theo chính sách giả định.

Trình tự cần phân biệt:

1. Duyệt trả 1 chiếc: tạo quyền và kế hoạch thu hồi, chưa có tồn về.
2. Nhận H1: xác nhận nhận vật thể; chưa mặc định nội dung.
3. Kiểm nhận L3 × 1: xác nhận hàng và tình trạng, sau đó mới ghi nhận dịch chuyển tồn phù hợp.
4. Duyệt và thực hiện hoàn 40.000 đồng: lưu tham chiếu giao dịch, người thực hiện và kết quả.
5. Đối soát xong giao dịch hoàn: kết thúc nghĩa vụ tài chính của TR-01.

Nếu chỉ nhận vỏ kiện rỗng, bước 3 phải ghi thực nhận bằng 0 và tạo sai lệch; không được tiếp tục như đã nhận đủ 1 chiếc. Chính sách có thể cho phép hoàn trước khi kiểm, nhưng khi đó phải ghi đó là quyết định hoàn trước và quản lý rủi ro riêng, không giả mạo kết quả kiểm nhận.

### 7.4. Bảng đối chiếu cuối tình huống

Giả định K4 đã giao thành công, H1 đã kiểm nhận và 40.000 đồng đã hoàn, đối soát hoàn tất:

| Dòng | Đặt gốc | Thực tế khách nhận qua các lần, gồm gửi bù | Đã trả được kiểm nhận | Khách còn giữ | Nghĩa vụ gửi bù còn mở |
|---|---:|---:|---:|---:|---:|
| L1: sổ tay | 6 | 6 | 0 | 6 | 0 |
| L2: bút | 4 | 4 | 0 | 4 | 0 |
| L3: bìa hồ sơ | 2 | 2 | 1 | 1 | 0 |

Với L3, doanh nghiệp đã chấp nhận chấm dứt nghĩa vụ đối với một chiếc bằng trả hàng và hoàn tiền, nên không còn nợ giao thêm một chiếc. Nếu chỉ tính “đặt 2, còn giữ 1, vậy thiếu 1” thì hệ thống sẽ xuất bù sai.

Đối chiếu tiền:

```text
COD gốc thực thu và đã đối soát:       300.000 đồng
COD kiện gửi bù K4:                         0 đồng
Hoàn theo TR-01, đã thực hiện:         40.000 đồng
Tiền ròng giữ lại sau hoàn:           260.000 đồng
Giá trị hàng khách giữ: 6×30.000 + 4×10.000 + 1×40.000 = 260.000 đồng
```

Sự khớp 260.000 đồng dựa vào các giả định giá và phí đã nêu. Không được suy rộng công thức này cho đơn có khuyến mại, phí không hoàn hoặc đổi hàng chênh giá mà chưa xác định chính sách.

Báo cáo COD gốc vẫn là thu 300.000 đồng, không sửa thành thu 260.000 đồng. Báo cáo hoàn ghi 40.000 đồng riêng. Một màn hình có thể hiển thị ròng 260.000 đồng nhưng phải cho người dùng mở được hai giao dịch gốc để giải thích.

### 7.5. Hồ sơ bàn giao kết quả và giải thích thiết kế

Bộ hồ sơ đầu ra của DH-720 phải cho người vận hành mở được các liên kết sau; các trạng thái dưới đây là kết quả sau khi hoàn thành các giả định ở mục 7.4, không phải giá trị điền sẵn từ lúc tạo yêu cầu.

| Hồ sơ hoặc đối tượng | Kết quả chốt | Căn cứ và liên kết bắt buộc |
|---|---|---|
| K2 và dòng L1 | Giữ bản khai gốc 3; kết luận xác minh thực tế đóng 2; giao nguyên kiện thành công | Phiên bản dùng khi bàn giao; lần giao có POD đúng phạm vi; kết luận điều tra được duyệt |
| TN-01 | Thiếu xác nhận 1, đã đáp ứng bù 1, còn mở 0 | L1–K2; quyết định gửi bù; K4 và kết quả giao phù hợp |
| K4 | L1 × 1; nguồn gửi bù TN-01; COD 0 | Quyền xuất bù 1, xác nhận đóng và bàn giao mới, bằng chứng hoàn thành giao |
| TR-01 và H1 | Kỳ vọng L3 × 1, thực nhận phù hợp 1, sai lệch 0; xử lý hoàn tất | K3–L3; quyết định trả; kiểm nhận H1; giao dịch hoàn và đối soát 40.000 đồng |
| COD gốc và hoàn tiền | Thu gốc 300.000 đồng; hoàn riêng 40.000 đồng; ròng 260.000 đồng | Bảng kê COD, tiền nộp, chứng từ hoàn; không ghi đè số thu gốc |

Ba lựa chọn thiết kế cần giải thích được khi nghiệm thu:

1. **Giữ bản khai gốc cùng kết luận xác minh:** K2 đã được bàn giao dựa trên bản khai 3 sổ. Nếu sửa mất bản đó, không còn tái hiện được căn cứ bàn giao; nếu cộng cả hai bản, lại tạo ra 5 sổ không có thực. Bởi vậy báo cáo phải chỉ rõ góc nhìn và hiệu lực của từng số.
2. **Nghĩa vụ và lần thực hiện là hai lớp:** TN-01 chỉ duyệt bù 1 sổ, còn K4 là cách thực hiện quyền đó. Tách hai lớp ngăn việc quét lại, in lại nhãn hoặc tạo lại yêu cầu vì mất mạng làm tăng quyền lợi; giao bù thất bại vẫn giữ nghĩa vụ đang mở, không xóa lịch sử kiện.
3. **Tách thu COD và hoàn tiền:** Người giao đã thu đúng 300.000 đồng không vì TR-01 mà trở thành đã thu 260.000 đồng. Hai sổ giao dịch liên kết cho phép kho, chăm sóc khách hàng và kế toán giải thích đồng thời hàng còn giữ và tiền ròng mà không sửa sai trách nhiệm nộp tiền của người giao.

**Nhánh ngoại lệ nghiệm thu:** Nếu H1 rỗng thì giữ kỳ vọng L3 × 1, thực nhận 0 và sai lệch thiếu 1; không tăng tồn bán được. TR-01 chuyển sang xử lý sai lệch, chưa có căn cứ ghi “đã hoàn tất theo kiểm nhận đủ”; nếu người có thẩm quyền vẫn duyệt hoàn trước/ngoại lệ, lưu riêng quyết định và rủi ro đó, không đổi thực nhận thành 1. Nếu K4 chỉ mới tạo nhãn hoặc giao thất bại, TN-01 cũng chưa được ghi đã đáp ứng bù 1.

## 8. Quét trùng, cập nhật muộn và mất kết nối

### 8.1. Phân biệt ba loại trùng

| Tình huống | Cách nhận biết theo nghiệp vụ | Xử lý |
|---|---|---|
| Gửi lại cùng sự kiện do mạng lỗi | Cùng mã sự kiện nguồn và nội dung hợp lệ | Ghi nhận một tác động, trả lại kết quả đã xử lý |
| Nhân viên quét lại cùng kiện tại cùng bước | Mã sự kiện khác nhưng cùng kiện, bước và giao dịch nghiệp vụ | Lưu quan sát nếu cần, không cộng thêm số lượng hoặc tạo thêm khoản COD |
| Một lần giao mới sau lần trước thất bại | Mã lần giao khác, quan hệ tiếp tục rõ ràng | Ghi nhận lần tác nghiệp mới, không tự tạo đơn mới |

Chỉ so mã kiện và thời gian gần nhau là chưa đủ. Hai lần quét ở hai điểm bàn giao khác nhau có thể đều hợp lệ. Ngược lại, hai thông điệp khác thời điểm nhận vẫn có thể là cùng một thao tác được gửi lại.

Cần tách mã sự kiện, mã giao dịch đóng/chuyển thành phần và mã lần giao. Chống trùng ở một lớp không thay thế quy tắc ở các lớp khác. Cùng yêu cầu gửi bù TN-01 được bấm hai lần không được tạo hai quyền xuất hàng, kể cả hai lần bấm sinh hai mã thông điệp mới.

### 8.2. Ba mốc thời gian có ý nghĩa khác nhau

- **Thời điểm nghiệp vụ xảy ra:** thiết bị hoặc người tác nghiệp ghi nhận lúc đóng, bàn giao, giao hoặc kiểm hoàn.
- **Thời điểm hệ thống nhận:** lúc dữ liệu đến trung tâm.
- **Thời điểm chấp nhận có hiệu lực:** lúc hệ thống vượt kiểm tra và cho sự kiện tác động lên trạng thái hoặc số lượng.

Dữ liệu đến sau không có nghĩa nghiệp vụ xảy ra sau. Đồng hồ thiết bị cũng có thể sai. Khi sự kiện không phù hợp chuỗi bàn giao, chuyển vào chờ xác minh hoặc xử lý theo quy tắc xác định, không mù quáng sắp xếp bằng một timestamp.

Ví dụ sự kiện “đã giao K2” đến trước sự kiện “rời điểm trung chuyển K2” do thiết bị thứ hai mất mạng. Khi sự kiện rời điểm về muộn được chấp nhận là lịch sử hợp lệ, nó bổ sung đường đi, không làm K2 từ đã giao quay về đang vận chuyển. Nếu có bằng chứng giao nhập nhầm kiện thì cần quy trình đính chính có thẩm quyền; không coi mọi sự kiện giao là bất biến tuyệt đối bất chấp sai sót.

### 8.3. Đóng gói ngoại tuyến phải kiểm soát xung đột

Thiết bị mất mạng có thể lưu bản nháp và nhật ký thao tác để tiếp tục công việc trong phạm vi cho phép. Nhưng nếu hai trạm cùng sửa một kiện, chọn bản cập nhật đến cuối cùng có thể làm biến mất hàng của trạm kia.

Quy tắc minh họa:

- Khi ghi, mang theo phiên bản thành phần mà thiết bị đã dựa vào.
- Khi kết nối lại, nếu phiên bản nền đã thay đổi, không chốt tự động phần có xung đột.
- Kiện có xung đột chưa được giải quyết không được bàn giao như một kiện đủ điều kiện xuất.
- Người xử lý xem hai thao tác và kiểm đếm thực tế nếu cần; quyết định tạo một phiên bản hợp lệ, giữ nguyên nhật ký cũ.
- Nếu hàng đã ra khỏi quyền kiểm soát trước khi phát hiện, mở ngoại lệ bàn giao và khoanh trách nhiệm xác minh, không giả vờ có thể kiểm đếm ngay tại bàn đóng.

Chính sách cho phép làm việc ngoại tuyến đến mốc nào là một quyết định vận hành: chỉ được ghi nháp, được đóng nhưng chưa xuất, hay được bàn giao theo cơ chế dự phòng đã được phê duyệt. BA cần mô tả hệ quả và tiêu chí khôi phục, không chỉ ghi chung “hỗ trợ offline”.

## 9. Những câu hỏi cần chốt với vận hành

Một bản dữ liệu đẹp vẫn không giải quyết tranh chấp nếu quy trình chưa có chủ. Khi phân tích nghiệp vụ, cần làm rõ:

| Chủ đề | Câu hỏi cụ thể cần quyết định |
|---|---|
| Xác nhận đóng | Quét sản phẩm hay nhập số lượng? Trường hợp nào cần kiểm tra chéo? Ai chịu trách nhiệm chốt? |
| Phạm vi bàn giao | Bên nhận kiểm kiện, niêm phong hay từng món? Bằng chứng thể hiện giới hạn này ở đâu? |
| Sửa sau chốt | Ai được mở kiện? Khi nào phải tạo kiện mới? Khi nào chỉ điều chỉnh bản khai? |
| Thiếu hàng | Ai được kết luận thiếu? Ai duyệt gửi bù hoặc hoàn? Khi chưa đủ chứng cứ thì quản lý hồ sơ thế nào? |
| Trả hàng | Có cho trả một phần hoặc gom nhiều kiện xuất vào một kiện hoàn không? Ai kiểm nhận sai lệch? |
| Tài chính | COD gắn vận đơn hay từng kiện? Giao từng phần có được thu phần tương ứng? Gửi bù hoặc đổi hàng thu gì? |
| Tồn kho | Hàng hoàn qua bước kiểm nào mới trở lại tồn bán được? Hàng tìm thấy sau điều tra xử lý ra sao? |
| Ngoại tuyến | Mốc nào được tiếp tục, mốc nào bị chặn? Ai giải quyết xung đột sau đồng bộ? |

Không thu thập dữ liệu cá nhân không cần thiết vào thành phần kiện. Hồ sơ nên liên kết đến bằng chứng có kiểm soát truy cập thay vì chép ảnh chữ ký, số điện thoại và địa chỉ vào mọi dòng. Quyền xem, thời hạn lưu và khả năng truy cập bằng chứng phải phù hợp chính sách áp dụng; bộ phận kho không mặc nhiên cần toàn bộ dữ liệu thanh toán của khách.

## 10. Chuyển quy tắc thành tiêu chí nghiệm thu quan sát được

Các ví dụ sau kiểm tra tác động nghiệp vụ, không ràng buộc một kiến trúc phần mềm cụ thể.

### Đóng cùng một phần hàng vào hai kiện

**Cho trước:** L1 còn 1 sổ chưa phân bổ, hai trạm cùng dự kiến đưa sổ đó vào hai kiện khác nhau.

**Khi:** Cả hai yêu cầu chốt được gửi đến.

**Thì:** Tổng phân bổ có hiệu lực chỉ tăng tối đa 1 sổ. Yêu cầu không đủ điều kiện phải có kết quả rõ cho người thao tác, không được hiện cả hai kiện đã sẵn sàng xuất. Nhật ký cho thấy yêu cầu nào được chấp nhận.

### Kiện đã giao nhưng bị báo thiếu bên trong

**Cho trước:** K2 có POD nhận nguyên kiện và thu COD 110.000 đồng; TN-01 báo thiếu 1 sổ.

**Khi:** Nhân viên tiếp nhận phản ánh.

**Thì:** Tạo được hồ sơ liên kết L1–K2–lần giao, chưa tự sửa số lượng đóng hoặc xóa khoản thu. Kết quả giao nguyên kiện và tình trạng tranh chấp nội dung hiển thị riêng.

### Điều chỉnh bản khai sai

**Cho trước:** Bản khai K2 ghi 3 sổ, hồ sơ xác minh được duyệt kết luận chỉ đóng 2.

**Khi:** Người có quyền chấp nhận kết luận.

**Thì:** Xem lại được bản khai gốc, kết luận điều chỉnh, lý do, người duyệt và bằng chứng liên kết. Báo cáo hiện hành dùng cách diễn giải đã công bố, không cộng hai phiên bản thành 5 sổ và không tạo một chuyển động vật lý giả.

### Gửi bù không thu lại tiền

**Cho trước:** TN-01 được duyệt gửi bù 1 sổ, khách đã thanh toán phần này trong đơn gốc.

**Khi:** Tạo K4 và gửi lại cùng yêu cầu do mất phản hồi.

**Thì:** Chỉ có một nghĩa vụ xuất bù đang có hiệu lực cho phần được duyệt; thành phần K4 liên kết TN-01 và L1, COD bằng 0 theo quyết định. Hồ sơ chỉ hoàn thành khi kết quả thực hiện đáp ứng điều kiện chốt, không phải ngay khi in nhãn.

### Kiện hoàn có số lượng sai

**Cho trước:** H1 kỳ vọng 1 bìa hồ sơ theo TR-01.

**Khi:** Kiểm nhận không có bìa hồ sơ nào.

**Thì:** Thực nhận là 0, sai lệch là 1 còn thiếu so với kỳ vọng, không tăng tồn bán được. Yêu cầu gốc vẫn giữ kỳ vọng 1; việc hoàn tiền thực hiện theo chính sách và thẩm quyền, không dựa vào một kết quả kiểm nhận bị điền sẵn.

### Quét trùng và sự kiện đến muộn

**Cho trước:** K2 đã giao; hệ thống đã nhận một sự kiện giao và một khoản thu.

**Khi:** Cùng sự kiện giao được gửi lại, sau đó sự kiện trung chuyển hợp lệ của thời điểm trước giao mới đến.

**Thì:** Không tăng số lần giao thành công, số lượng hàng nhận hoặc tiền thu vì gửi lại. Sự kiện trung chuyển bổ sung lịch sử, không tự làm lùi trạng thái hiện hành. Mọi trường hợp không đủ căn cứ được đưa vào ngoại lệ có thể theo dõi.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Hệ quả trong vận hành | Cách sửa cụ thể |
|---|---|---|
| Chỉ ghi SKU và tổng số, gộp dòng mua với dòng tặng | Đếm đúng số món nhưng không biết quyền trả và khoản hoàn thuộc dòng nào | Giữ mã đơn, mã dòng, số lượng và đơn vị trên từng dòng thành phần; hàng lịch sử chưa phân được phải mở ngoại lệ, không đoán dòng |
| Coi chữ ký nhận nguyên kiện là xác nhận đủ từng sản phẩm | Bác khiếu nại thiếu không có căn cứ hoặc buộc người giao xác nhận điều họ không kiểm | Lưu phạm vi POD; tách kết quả giao vật thể với hồ sơ tranh chấp nội dung; tra bằng chứng đóng và bàn giao |
| Sửa trực tiếp bản khai K2 từ 3 thành 2 sau điều tra | Xóa căn cứ bàn giao và làm báo cáo lịch sử không giải thích được | Giữ bản gốc, kết luận xác minh, người duyệt và lý do; không tạo chuyển động hàng giả khi chỉ sửa thông tin |
| Tạo nhãn gửi bù là đóng ngay hồ sơ thiếu | Khách vẫn chưa nhận hàng nhưng hệ thống báo hết nghĩa vụ | Chỉ đóng phần bù khi có kết quả thực hiện đáp ứng điều kiện; lần giao bù thất bại vẫn liên kết nghĩa vụ gốc |
| Nhận kiện hoàn là nhập đủ hàng khai báo vào tồn bán được | Kiện rỗng, sai SKU hoặc hàng hỏng cũng thành hàng có thể bán | Tách nhận vật thể, kiểm đếm, đánh giá tình trạng và quyết định tồn; giữ cả kỳ vọng lẫn thực nhận theo dòng |
| Cho mọi kiện sao chép COD tổng, rồi giảm khoản thu gốc khi có hoàn | Thu lại tiền ở kiện bù hoặc làm lệch trách nhiệm tiền đã thu của người giao | Chốt phân bổ thu theo chính sách, kiện bù đã thanh toán đặt COD 0; ghi giao dịch hoàn riêng và đối soát với bảng kê gốc |
| Chọn cập nhật đến sau làm bản thành phần đúng, kể cả bản ngoại tuyến cũ | Mất phần hàng của trạm khác hoặc làm lùi trạng thái đã giao | Kiểm tra phiên bản nền, giữ nhật ký và cách ly xung đột; chỉ bổ sung lịch sử cho sự kiện muộn hợp lệ, không áp dụng lại tác động |

## Bài thực hành

Mỗi bài dưới đây là tình huống độc lập với DH-720 và với các bài khác; không cộng gộp số lượng hay tiền giữa các bài.

### 1. Nhiều dòng đơn cùng SKU

**Đầu vào:** Đơn có hai dòng cùng SKU sổ tay: L1 mua 2 chiếc, L2 được tặng 1 chiếc. K1 chỉ ghi chung “sổ tay × 3”. Khách trả một chiếc; chưa có dữ liệu hoặc chính sách được duyệt xác định chiếc trả thuộc dòng nào, cũng chưa có giá thanh toán được cung cấp.

**Đầu ra yêu cầu:** Chỉ ra vì sao kho có thể kiểm đếm đúng mà tài chính vẫn chưa xác định được tiền hoàn. Lập hai dòng thành phần cần có khi đóng gói mới và nêu cách xử lý hồ sơ lịch sử K1, không tự gán chiếc trả vào dòng mua hoặc dòng tặng.

### 2. Nhận hoàn khác khai báo

**Đầu vào:** Yêu cầu trả R2 được duyệt 2 bút thuộc L2. Kiện hoàn thực nhận 1 bút đúng SKU và 1 sổ tay chưa xác định nguồn. Chưa có quyết định hoàn tiền; tình trạng hàng cần kiểm trước khi xác định được tồn bán được.

**Đầu ra yêu cầu:** Lập bảng kỳ vọng–thực nhận phù hợp–sai lệch theo SKU; chỉ ra hàng nào đủ căn cứ gắn vào R2 và hàng nào cần xử lý riêng. Nêu bước tiếp theo đối với tồn và tiền, giải thích vì sao “tổng có 2 món” không đủ để chốt nhận đủ.

### 3. Gửi bù thất bại và bấm tạo lại

**Đầu vào:** TN-02 được duyệt gửi bù một sản phẩm, COD 0. Kiện bù giao thất bại rồi hoàn về và đã kiểm nhận đủ. Người dùng bấm tạo lại hai lần vì ứng dụng chậm. Không có quyết định tặng thêm hoặc hoàn tiền, phần thiếu chưa được giải quyết bằng cách nào khác.

**Đầu ra yêu cầu:** Xác định nghĩa vụ còn mở, dữ liệu phải giữ từ kiện bù đầu và giới hạn lần xuất lại. Viết hai tiêu chí Cho trước–Khi–Thì: một cho hai lần bấm và một cho điều kiện kết thúc TN-02.

### 4. Xung đột ngoại tuyến, cập nhật muộn và lệch COD

**Đầu vào:** Đơn DH-910 có dòng L9 mua 4 sổ tay, đơn giá thanh toán 25.000 đồng/chiếc, không có phí hay ưu đãi. Thành phần phiên bản 2 đã chốt: P1 có L9 × 2, P2 có L9 × 2; COD mỗi kiện 50.000 đồng. Trạm B ngoại tuyến còn giữ phiên bản 1 và gửi yêu cầu đưa thêm 1 sổ vào P2; không có quyền xuất bù. P1 đã giao nguyên kiện, sự kiện giao E1 được gửi lại đúng cùng mã và nội dung; sự kiện trung chuyển hợp lệ xảy ra trước giao đến muộn. P2 chưa giao. Bảng kê ghi thực thu P1 là 50.000 đồng nhưng tiền người giao nộp mới có 40.000 đồng; khoản chênh chưa được giải thích hoặc phê duyệt.

**Đầu ra yêu cầu:** Lập bảng quyết định cho bốn đầu vào bất thường: bản ngoại tuyến, E1 gửi lại, trung chuyển muộn và lệch tiền. Nêu thành phần hiện hành, kết quả giao từng kiện, số hàng chưa có bằng chứng giao, COD khách đã trả, tiền đã nộp và chênh lệch còn mở. Viết một tiêu chí chặn chốt sai và một tiêu chí không làm lùi trạng thái P1.

<details>
<summary>Đáp án gợi ý bài thực hành</summary>

### 1. Nhiều dòng đơn cùng SKU

Thành phần khi đóng mới cần hai dòng tách biệt: K1–L1–sổ tay–2 chiếc và K1–L2–sổ tay–1 chiếc, cùng phiên bản chốt. Tổng vẫn là 3 chiếc, nhưng liên kết dòng phân biệt nghĩa vụ mua với quyền lợi tặng; kho đếm 3 không quyết định được quyền hoàn tiền của từng dòng.

Với K1 lịch sử, giữ nguyên bản ghi đã dùng, ghi thiếu liên kết dòng và mở hồ sơ xác minh theo đơn, chứng từ bán và chính sách được duyệt. Không gán chắc chắn chiếc trả thuộc L1 hay L2 từ số lượng tổng; tiền hoàn chưa tính được vì thiếu cả căn cứ phân dòng lẫn giá/chính sách áp dụng. Quyết định ngoại lệ nếu có phải có người duyệt và lý do, không giả tạo lịch sử phân bổ đã biết từ đầu.

### 2. Nhận hoàn khác khai báo

| Hàng | Kỳ vọng theo R2 | Thực nhận phù hợp R2 | Sai lệch / xử lý |
|---|---:|---:|---|
| Bút L2 | 2 | 1 | Thiếu 1 so với kỳ vọng, giữ R2 và kết quả kiểm nhận tách riêng |
| Sổ tay chưa rõ nguồn | 0 | 0 | Thực nhận ngoài kỳ vọng 1 sổ; lập dòng hàng chưa rõ nguồn và xác minh riêng |

Chỉ 1 bút có đủ liên kết hàng và dòng để ghi là thực nhận phù hợp R2; còn phải đánh giá tình trạng trước quyết định tồn bán được. Một sổ vẫn phải được ghi nhận là vật thể có thật trong khu vực xử lý ngoại lệ, không biến mất vì cột “phù hợp R2” bằng 0 và không bù cho bút thiếu. Người có thẩm quyền quyết định khoản hoàn theo kết quả và chính sách, không tự hoàn cho 2 bút chỉ vì đã đếm tổng 2 món.

### 3. Gửi bù thất bại và bấm tạo lại

Nghĩa vụ bù còn 1 sản phẩm vì khách chưa nhận phần được duyệt. Giữ mã kiện bù đầu, thành phần, COD 0, các lần giao, bằng chứng thất bại, hành trình hoàn và kiểm nhận; kiện về không xóa lần thực hiện đó. Chỉ được có tối đa 1 sản phẩm đang được thực hiện lại cho phần quyền bù còn mở, với điều kiện lần trước đã chấm dứt và hàng/nguồn xuất mới đủ điều kiện. Không tự cho rằng hàng hoàn là tồn bán được chỉ vì đếm đủ nếu chưa có đánh giá cần thiết.

- **Cho trước** TN-02 còn quyền bù 1, lần bù trước đã thất bại và hoàn đủ; **Khi** hai yêu cầu tạo lại được gửi; **Thì** chỉ một quyền xuất lại cho 1 sản phẩm được chấp nhận, yêu cầu còn lại trả kết quả đã xử lý hoặc bị chặn với lý do rõ, không tạo hai kiện xuất đồng thời cho cùng phần bù.
- **Cho trước** kiện bù mới đã liên kết TN-02; **Khi** mới tạo nhãn hoặc giao thất bại; **Thì** TN-02 chưa hoàn tất; chỉ khi có kết quả giao đáp ứng điều kiện được chốt hoặc phương án giải quyết thay thế được duyệt và thực hiện thì nghĩa vụ tương ứng mới đóng. Điều kiện này ngăn đồng nhất lệnh xuất với việc khách đã nhận.

### 4. Xung đột ngoại tuyến, cập nhật muộn và lệch COD

| Đầu vào | Quyết định | Tác động được phép |
|---|---|---|
| Trạm B gửi thêm 1 từ nền phiên bản 1 | Chặn chốt tự động; giữ yêu cầu để giải quyết xung đột và xác minh hàng tại trạm | Không thay phiên bản 2, không tăng phân bổ từ 4 lên 5; không được xem yêu cầu cũ là quyền bù |
| E1 gửi lại cùng mã và nội dung | Nhận diện cùng sự kiện đã xử lý | Không thêm lần giao, số hàng hoặc khoản thu; kết quả P1 giữ nguyên |
| Trung chuyển trước giao đến muộn, đã xác minh hợp lệ | Bổ sung nhật ký theo thời điểm nghiệp vụ | Không làm P1 lùi về đang trung chuyển, không thay phạm vi POD |
| Thu 50.000 nhưng nộp 40.000 đồng | Mở chênh đối soát 10.000 đồng, giao người xử lý theo thẩm quyền | Khách vẫn đã trả 50.000; trách nhiệm nộp của người giao chưa được đối soát xong |

Thành phần hiện hành vẫn P1 × 2 và P2 × 2, tổng L9 là 4. P1 giao nguyên kiện thành công, P2 chưa giao nên còn 2 sổ theo bản thành phần nằm trong kiện chưa có bằng chứng giao; không khẳng định khách đã kiểm đủ 2 sổ trong P1 vì POD chỉ ở cấp kiện. Khách đã trả COD 50.000 đồng, người giao đã nộp 40.000 đồng, chênh còn mở 10.000 đồng; COD dự kiến P2 chưa giao còn 50.000 đồng, không cộng thành khoản thực thu.

- **Cho trước** L9 đã phân bổ đủ 4 ở phiên bản 2; **Khi** bản nền phiên bản 1 yêu cầu thêm 1 vào P2; **Thì** không chốt bản mới, không hiện P2 đã sẵn sàng theo yêu cầu xung đột; lưu yêu cầu và điều kiện giải quyết bằng kiểm tra phiên bản, quyền đáp ứng và hàng thực tế.
- **Cho trước** P1 đã có E1 giao thành công; **Khi** sự kiện trung chuyển xảy ra trước giao được chấp nhận đến muộn; **Thì** lịch sử có thêm mốc hợp lệ nhưng kết quả hiện hành vẫn đã giao. Đây là bổ sung diễn biến, không phải giao lại hay đính chính giao sai.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã SKU không thay được mã dòng đơn trong thành phần kiện?
2. Quét mã kiện ở điểm trung chuyển chứng minh điều gì, và không chứng minh điều gì về ruột kiện?
3. Khi điều tra phát hiện bản khai sai nhưng không có hàng vừa được di chuyển, vì sao không lập sự kiện lấy hàng ra khỏi kiện?
4. Một kiện hoàn có thể chứa hàng từ hai kiện xuất không, và phải kiểm soát quyền trả ở cấp nào?
5. Vì sao gửi bù lần hai sau một lần giao thất bại không có nghĩa là khách được hưởng thêm một sản phẩm?
6. Tiền ròng sau hoàn có được dùng để thay số COD gốc đã thu trên bảng kê không? Vì sao?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. SKU chỉ định hàng/biến thể trong phạm vi quản lý, không phân biệt các nghĩa vụ mua, tặng, chủ hàng hoặc điều kiện thương mại khác nhau. Mã dòng đơn giữ nguồn quyền lợi để hoàn đúng tiền và tồn cho đúng bên.
2. Sự kiện ghi nhận kiện tại điểm quét theo thông tin được xác minh. Nó không tự chứng minh từng sản phẩm đã được kiểm đếm; suy từ mã kiện ra việc đã quét từng món sẽ mở rộng sai phạm vi bằng chứng.
3. Đó là sửa nhận định dữ liệu theo hồ sơ xác minh, không phải thao tác vật lý mới. Giữ bản khai gốc và kết luận điều chỉnh giúp tái hiện việc bàn giao mà không làm sai luồng xuất–nhập thực tế.
4. Có thể, nếu chính sách cho phép gom hàng hoàn. Kiểm quyền và số lượng theo dòng hàng gốc cùng các lần trả đã có, đồng thời liên kết kiện hoàn với từng phần nguồn, vì đổi bao bì không tạo thêm quyền trả.
5. Nghĩa vụ được duyệt chỉ có một phần còn mở; các kiện là những lần thực hiện nghĩa vụ đó. Khi lần trước thất bại, xuất lại là thử đáp ứng phần chưa hoàn thành, phải kiểm soát không có hai lần đang xuất trùng cho cùng quyền bù.
6. Không. Khoản thu gốc và giao dịch hoàn phản ánh hai sự kiện cùng trách nhiệm đối soát khác nhau; màn hình có thể hiển thị ròng nhưng phải giữ và tra lại được cả hai số gốc cùng chứng từ liên kết.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng thành phần truy được mã đơn, mã dòng đơn, SKU/biến thể, số lượng, đơn vị và phiên bản kiện có hiệu lực.
- [ ] Cùng SKU ở dòng mua và dòng tặng không bị gộp mất nguồn nghĩa vụ; trường hợp lịch sử thiếu dữ liệu có đường xử lý ngoại lệ.
- [ ] Tổng phân bổ hiện hành không vượt quyền đáp ứng; chuyển kiện có hai vế và không cho bàn giao khi giao dịch đang dang dở.
- [ ] Tra lại được bản khai tại từng lần bàn giao, bản điều chỉnh và người duyệt; sửa thông tin không sinh chuyển động vật lý giả.
- [ ] POD ghi rõ nhận nguyên kiện hay kiểm từng dòng; hồ sơ thiếu nội dung tồn tại độc lập với kết quả giao kiện.
- [ ] Mỗi phần thiếu có giới hạn giải quyết, các lần gửi bù liên kết hồ sơ gốc và không đóng chỉ vì đã in nhãn.
- [ ] Kiện hoàn giữ kỳ vọng, thực nhận theo hàng và sai lệch; hàng rỗng, sai SKU hoặc chưa rõ nguồn không được nhập thành hàng phù hợp.
- [ ] Quyết định tồn sau kiểm nhận và quyết định hoàn/thu chênh lệch có thẩm quyền, bằng chứng và kết quả riêng.
- [ ] Quét lại hoặc gửi lại sự kiện không tăng số lượng/tiền; mốc muộn hợp lệ không tự làm lùi trạng thái đã giao.
- [ ] Bản ngoại tuyến dùng phiên bản cũ được chặn chốt tự động khi xung đột; giữ đủ nhật ký và người xử lý trước khi xuất.
- [ ] COD dự kiến, thực thu, tiền nộp, chênh đối soát và tiền hoàn được phân biệt; kiện bù đã thanh toán không thu lại tiền.
- [ ] Bằng chứng được liên kết với phạm vi truy cập và thời hạn lưu phù hợp, không sao chép dữ liệu cá nhân không cần thiết vào mọi dòng hàng.

## Kết luận

Ghi thành phần kiện không chỉ là in danh sách hàng. Đó là duy trì mối nối có phiên bản giữa dòng đơn, vật thể được bàn giao, kết quả giao nhận, khiếu nại, hàng hoàn và khoản tiền liên quan.

Một thiết kế tốt trả lời được ba câu hỏi tách biệt: **đã khai đóng gì, có bằng chứng thực nhận gì, và còn nghĩa vụ gì với khách**. Khi ba câu hỏi này có dữ liệu và quy tắc riêng, doanh nghiệp có thể xử lý giao thiếu, đổi trả và gửi bù mà không sửa mất lịch sử, cộng trùng hàng hoặc thu lại COD đã thu.

## Tài liệu tham khảo

1. [GS1 — EPCIS Standard, Release 2.0](https://ref.gs1.org/standards/epcis/2.0.1/). Tra mục AggregationEvent để đối chiếu quan hệ kiện–thành phần, cùng các mục thời gian sự kiện và ErrorDeclaration để phân biệt thay đổi vật lý với khai báo sai cần giữ lịch sử.
2. [GS1 — Core Business Vocabulary Standard, Release 2.0](https://ref.gs1.org/standards/cbv/2.0.0/). Tra các bước packing, unpacking, inspecting và các khái niệm completeness_inferred/completeness_verified để làm rõ phạm vi quan sát so với kiểm chứng nội dung.
3. [GS1 GO — What is an SSCC and how is it allocated and structured?](https://support.gs1.org/support/solutions/articles/43000734330-what-is-an-sscc-and-how-is-it-allocated-and-structured-). Tra phạm vi định danh đơn vị logistics như kiện/thùng/pallet, làm cơ sở tách mã vật thể khỏi dòng hàng và bản khai nội dung.

Các nguồn trên hỗ trợ cách mô tả định danh và sự kiện logistics; chúng không tự quy định chính sách hoàn tiền, quyền trả, đồng kiểm hay phân bổ COD của doanh nghiệp. Các quy tắc và mã hồ sơ trong bài là thiết kế minh họa cần được các bên vận hành và tài chính xác nhận trước khi áp dụng.
