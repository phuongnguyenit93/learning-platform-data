# Giao cho lễ tân, bảo vệ hoặc người nhận thay theo điều kiện được phép

> **Trọng tâm bài học:** Phân tích việc giao cho lễ tân, bảo vệ hoặc người nhận thay như một lần bàn giao có căn cứ cho phép, đúng phạm vi kiện và có bằng chứng tiếp nhận. **Nguyên tắc cốt lõi:** Chỉ công nhận kết quả khi đồng thời đạt điều kiện dịch vụ, người nhận thay, hàng, tiền và POD; không dùng một lần quét hoặc một ảnh chụp để thay thế những điều kiện còn thiếu.

## Mục tiêu học tập

- Phân biệt đơn hàng, vận đơn, kiện hàng và lần giao khi xác định phạm vi nhận thay.
- Lập bảng quyết định cho chỉ định đích danh, chỉ định theo vai trò và chỉ dẫn mâu thuẫn.
- Xác định bộ bằng chứng tối thiểu gắn người nhận thay, căn cứ cho phép, tập kiện và khoản COD.
- Suy ra trạng thái hàng, lần giao và tiền từ nhật ký quét, POD và bảng kê COD khi giao một phần.
- Viết tiêu chí nghiệm thu cho gửi lại sự kiện, cập nhật sai thứ tự, mất kết nối và sửa sai người nhận thay.

Giao đúng địa chỉ chưa đồng nghĩa với giao đúng người được phép nhận. Trong giao hàng chặng cuối, lễ tân tòa nhà, bảo vệ cổng hoặc đồng nghiệp có thể giúp hoàn tất bàn giao, nhưng cũng có thể trở thành điểm phát sinh thất lạc, tranh chấp hoặc lệch tiền thu hộ nếu đơn vị giao hàng mặc nhiên coi họ là người nhận hợp lệ.

Bài học này tập trung vào cách phân tích điều kiện cho phép nhận thay, bằng chứng phải có và kết quả cần ghi nhận trong quy trình thực hiện giao hàng. Phạm vi là hàng hóa thông thường, vận chuyển hợp lệ. Các mã, tên người, số tiền và tình huống dưới đây đều là dữ liệu học tập giả lập. Điều kiện cụ thể phải lấy từ dịch vụ, hợp đồng và chính sách vận hành đang được phê duyệt của doanh nghiệp; không xem ví dụ là quy định pháp lý hoặc chính sách dùng chung cho mọi hãng.

## 1. Xác định đúng đối tượng đang được bàn giao

Cần phân biệt bốn đối tượng trước khi xây dựng quy tắc nhận thay:

| Đối tượng | Ý nghĩa trong nghiệp vụ | Điều cần lưu ý khi nhận thay |
|---|---|---|
| Đơn hàng | Nhu cầu mua hoặc giao hàng của khách | Một đơn có thể tách thành nhiều kiện và nhiều vận đơn; không tự đóng cả đơn khi mới nhận một kiện |
| Kiện hàng | Đơn vị vật lý có mã nhận diện được quét và bàn giao | Phải biết chính xác kiện nào đã chuyển cho người nhận thay, kiện nào vẫn do tài xế giữ |
| Vận đơn | Hồ sơ thực hiện vận chuyển theo dịch vụ và phạm vi đã xác định | Chứa hoặc tham chiếu điều kiện giao, địa chỉ, người nhận, COD và các kiện thuộc phạm vi vận chuyển |
| Lần giao | Một lượt thực hiện giao, có mã riêng, thời gian, người thực hiện và kết quả | Một vận đơn có thể có nhiều lần giao; một lần thất bại không xóa lịch sử những lần trước |

Ngoài ra cần tách **người nhận ghi trên vận đơn**, **người nhận thay thực tế**, **người trả tiền** và **người phê duyệt ngoại lệ**. Bốn vai trò có thể do cùng một người đảm nhiệm, nhưng không được mặc định là một.

Ví dụ: đơn `DH-730` có hai kiện `K-730-A`, `K-730-B` trên vận đơn `VD-730`. Tài xế thực hiện lần giao `LG-730-02`. Chị An là người nhận trên vận đơn, anh Bình là lễ tân nhận thay, còn chị An thanh toán bằng đường dẫn được doanh nghiệp hỗ trợ. Hồ sơ phải thể hiện anh Bình đã giữ kiện nào và khoản thanh toán thuộc về vận đơn nào; không ghi anh Bình thành người mua hay người đã thanh toán nếu không đúng thực tế.

Điểm kết thúc của nghiệp vụ này là **bàn giao cho người nhận thay được phép**. Không tự suy ra rằng hàng đã được người nhận cuối cùng lấy từ quầy lễ tân. Nếu dịch vụ còn theo dõi bước nhận lại từ lễ tân, đó là một sự kiện tiếp theo, không phải lý do để sửa lịch sử bàn giao ban đầu.

## 2. Thế nào là một lần nhận thay hợp lệ?

Một lần nhận thay chỉ được công nhận khi đồng thời đáp ứng các nhóm điều kiện đã được dịch vụ xác định:

1. **Dịch vụ cho phép:** loại hàng, gói giao và yêu cầu của bên gửi không cấm nhận thay hoặc không bắt buộc giao trực tiếp cho đích danh người nhận.
2. **Có căn cứ cho phép phù hợp:** người hoặc tổ chức có quyền chỉ định đã cho phép đúng đối tượng hoặc nhóm vai trò nhận thay, đúng địa điểm và đúng phạm vi.
3. **Đối chiếu được người nhận thay:** có đủ thông tin theo chính sách để xác định người đang nhận là người hoặc vai trò được cho phép.
4. **Hàng và tiền đủ điều kiện:** đúng kiện, đủ điều kiện kiểm tra khi nhận; nghĩa vụ COD và phí tại thời điểm giao được xử lý đúng quy tắc.
5. **Ghi nhận được bàn giao:** người nhận thay đồng ý nhận; có bằng chứng giao hàng đáp ứng yêu cầu của dịch vụ, gắn với đúng kiện và lần giao.

Có thể mô tả điều kiện quyết định như sau:

```text
Cho phép bàn giao cho người nhận thay
= dịch vụ cho phép
  VÀ căn cứ cho phép còn hiệu lực, đúng phạm vi
  VÀ đối chiếu người nhận thay đạt
  VÀ điều kiện hàng/tiền đạt
  VÀ bằng chứng bắt buộc có thể hoàn thành
```

Đây là điều kiện kết hợp, không phải bảng chấm điểm. Có bốn điều kiện đạt cũng không bù được việc một điều kiện bắt buộc bị thiếu.

### 2.1. Căn cứ cho phép phải trả lời được những gì?

- Ai có quyền cho phép: người nhận được xác thực, bên gửi theo hợp đồng hay người quản lý được ủy quyền của tổ chức?
- Cho ai nhận: một người có tên, nhóm lễ tân của một tòa nhà hay bộ phận tiếp nhận của doanh nghiệp?
- Nhận ở đâu: quầy tiếp nhận của địa chỉ giao, cổng bảo vệ hay một điểm khác đã được duyệt?
- Nhận những gì: toàn bộ vận đơn, danh sách kiện hay chỉ một phần cụ thể?
- Trong thời gian nào: một lần giao, một ngày hay một khoảng thời gian có hiệu lực?
- Kèm điều kiện nào: phải thu COD trước, không giao kiện có dấu hiệu hư hỏng, phải có xác nhận của lễ tân, hoặc không chấp nhận để hàng không người trông giữ?
- Khi nào bị thu hồi và cách tài xế biết việc thu hồi?

Không phải nguồn nào cũng có cùng giá trị. Ghi chú do người gửi khai báo, thông tin người nhận đã xác thực qua kênh được duyệt và lời nói của một người đứng ở cổng là ba loại căn cứ khác nhau. Hệ thống phải lưu loại nguồn và tham chiếu tới bằng chứng, thay vì chỉ lưu một ô “đồng ý nhận thay”.

Ví dụ “giao lễ tân” chỉ đủ rõ khi doanh nghiệp đã xác định được lễ tân nào, ở đâu, cho những kiện nào và với điều kiện gì. Chỉ dẫn này không tự cho phép để kiện ở hành lang hoặc giao cho bảo vệ của tòa nhà bên cạnh.

### 2.2. Xử lý chỉ dẫn mâu thuẫn

Một yêu cầu giao trực tiếp được áp dụng cho dịch vụ không được tự bỏ qua vì tài xế vừa nhận cuộc gọi “cứ gửi bảo vệ”. Cần xác định rõ chính sách nào được phép thay đổi, ai có quyền thay đổi và việc thay đổi có cần ghi nhận trước bàn giao hay không.

Khi hai chỉ dẫn xung đột mà chưa xác định được thẩm quyền, dừng bàn giao và chuyển xử lý theo luồng ngoại lệ. Không lựa chọn chỉ dẫn mới nhất một cách máy móc. Một ghi chú mới hơn chưa chắc hợp lệ hơn một ràng buộc dịch vụ đã được phê duyệt.

Trưởng ca cũng không mặc nhiên có quyền bỏ qua mọi điều kiện. Quyền phê duyệt phải gắn với loại ngoại lệ cụ thể. Phê duyệt bổ sung người nhận thay khác với phê duyệt giảm COD hoặc cho giao không cần bằng chứng.

## 3. Luồng thực hiện từ trước khi đến đến khi rời điểm giao

```mermaid
flowchart TD
    A["Chuẩn bị vận đơn, kiện và lần giao"] --> B{"Dịch vụ và căn cứ nhận thay hợp lệ?"}
    B -->|Không hoặc chưa rõ| X["Chưa bàn giao; giữ hàng và xử lý ngoại lệ"]
    B -->|Có| C["Đối chiếu người nhận thay và điểm tiếp nhận"]
    C --> D{"Đúng người hoặc vai trò, đúng điểm?"}
    D -->|Không| X
    D -->|Có| E["Quét tập kiện và kiểm tra tình trạng"]
    E --> F{"Tập kiện, COD và POD đủ điều kiện?"}
    F -->|Không| X
    F -->|Có| G["Bàn giao tập kiện; ghi người nhận thực tế và POD"]
    G --> H["Ghi kết quả tại thiết bị; đồng bộ hoặc chờ đồng bộ theo chính sách"]
    H --> I["Xác thực dữ liệu; tổng hợp kết quả kiện và lần giao"]
    I --> J["Thông báo đúng tập kiện; theo dõi hàng còn lại và đối soát COD"]
```

Sơ đồ mô tả quyết định trước bàn giao và xử lý kết quả sau bàn giao. Nếu đã bàn giao vật lý nhưng dữ liệu sau đó bị từ chối, phải mở ngoại lệ để xác định người giữ hàng thực tế, không quay về nhánh “giữ hàng” như thể tài xế chưa giao. Nhánh ngoại tuyến chỉ được đi tiếp khi các điều kiện riêng ở mục 7.3 đã đạt.

### Bước 1 — Chuẩn bị thông tin cho lần giao

Trước khi đi, ứng dụng giao nhận cần thể hiện tối thiểu:

- Mã vận đơn, mã các kiện và mã lần giao đang thực hiện.
- Địa chỉ, điểm tiếp nhận được phép và thông tin liên hệ cần thiết.
- Nhận thay có được phép không; căn cứ và giới hạn cho phép.
- Số tiền phải thu, loại thanh toán được hỗ trợ và khả năng giao một phần.
- Các loại bằng chứng bắt buộc, cách xử lý nếu mất kết nối.

Tài xế không cần xem toàn bộ hồ sơ mua hàng để giao một kiện. Chỉ hiển thị dữ liệu cần thiết cho việc xác định đúng hàng, đúng người, đúng tiền và đúng nơi.

### Bước 2 — Xác định nhu cầu nhận thay tại điểm giao

Người nhận không có mặt không có nghĩa là tự động chuyển sang giao lễ tân. Tài xế cần kiểm tra đã có chỉ định hợp lệ hay phải xin xác nhận mới qua kênh được duyệt.

Nếu đã có chỉ định nhận thay còn hiệu lực thì thực hiện đúng phạm vi đó. Nếu chưa có, việc gọi hoặc gửi yêu cầu xác nhận phải theo quy trình liên hệ của doanh nghiệp. Gọi không nghe máy không được xem là đồng ý. Việc bảo vệ nói “ngày nào tôi cũng nhận” cũng không thay thế căn cứ cho phép của vận đơn hiện tại.

Không được dùng OTP đăng nhập, mã ngân hàng hoặc mã dùng cho mục đích khác làm bằng chứng đồng ý nhận thay. Nếu doanh nghiệp sử dụng mã xác nhận giao hàng, phải xác định rõ mã đó xác nhận việc gì, ai được nhận và ai được phép cung cấp; không mặc định mọi mã xác nhận đều có cùng ý nghĩa.

### Bước 3 — Đối chiếu người và điểm tiếp nhận

Đối chiếu theo mức cần thiết đã quy định, chẳng hạn:

- Tên người nhận thay hoặc vai trò tiếp nhận.
- Tên đơn vị hoặc quầy lễ tân đúng địa chỉ.
- Tham chiếu chỉ định nhận thay còn hiệu lực.
- Xác nhận người đó đồng ý tiếp nhận các kiện được liệt kê.

Không yêu cầu sao chụp giấy tờ tùy thân như bước mặc định cho mọi trường hợp. Nếu một dịch vụ có yêu cầu đối chiếu định danh cụ thể, doanh nghiệp phải quy định căn cứ, dữ liệu tối thiểu, quyền truy cập và thời hạn lưu. Ảnh người, số giấy tờ, số điện thoại riêng và thông tin cư dân khác không được thu thập tùy tiện.

Nếu lễ tân chỉ nhận tại quầy nhưng tài xế đang đứng ngoài cổng, cần tới đúng điểm bàn giao. Nếu không được vào và điểm ngoài cổng chưa được cho phép, phải xử lý như một thay đổi điểm giao, không tự coi là tương đương.

### Bước 4 — Đối chiếu kiện và điều kiện tiếp nhận

Quét từng kiện dự kiến bàn giao, kiểm tra số lượng với danh sách thuộc vận đơn. Nếu dịch vụ cho phép kiểm tra tình trạng bao bì hoặc lập ghi nhận bất thường, thực hiện trước khi xác nhận bàn giao.

Người nhận thay có thể chỉ đồng ý nhận một kiện, hoặc từ chối kiện móp rách. Kết quả phải ghi theo từng kiện. Không yêu cầu người nhận thay ký “đủ hai kiện” khi thực tế họ chỉ tiếp nhận một kiện.

Việc người nhận thay được nhận hàng không tự cho phép họ mở hàng, đổi địa chỉ, thay đổi người mua, thay đổi COD hoặc chấp nhận chênh lệch hàng hóa. Mỗi quyền phải có quy tắc riêng.

### Bước 5 — Xử lý tiền thu tại điểm giao

Nếu phải thu COD trước hoặc đồng thời với bàn giao, chỉ hoàn tất khi điều kiện tiền đã đạt theo phương thức được doanh nghiệp chấp nhận. Lời hứa “người nhận sẽ trả sau” không tương đương đã thu tiền.

Nếu người nhận thanh toán từ xa, tài xế phải dựa vào xác nhận thanh toán trong hệ thống hoặc nguồn được phê duyệt. Ảnh chụp màn hình do bất kỳ người nào đưa ra không tự đủ điều kiện đánh dấu đã thanh toán. Nếu trạng thái thanh toán chưa xác nhận, giữ hàng và theo luồng chờ hoặc không giao được phù hợp.

Không tự chia COD theo số kiện khi giao một phần. Số tiền cho tập kiện được giao phải đến từ chính sách hoặc phương án phân bổ đã được duyệt trước khi bàn giao. Nếu vận đơn không hỗ trợ giao một phần có thu tiền, không bàn giao một phần rồi tìm cách sửa tiền sau.

### Bước 6 — Hoàn thành bằng chứng và thông báo kết quả

Bằng chứng giao hàng, thường gọi là POD, cần mô tả đúng việc đã xảy ra: người nào hoặc vai trò nào nhận, ở đâu, nhận kiện nào, vào lần giao nào, dựa trên căn cứ cho phép nào.

Sau khi đủ điều kiện, ghi kết quả bàn giao theo từng kiện, tổng hợp kết quả vận đơn và gửi thông báo qua kênh dịch vụ. Thông báo nên nêu rõ “đã bàn giao cho lễ tân tại quầy tiếp nhận” thay vì “anh/chị đã nhận hàng”. Thông tin này giúp người nhận tìm đúng điểm lấy hàng và không nhầm người nhận cuối cùng với người nhận thay.

Thông báo là kết quả của bàn giao, không phải cách hợp thức hóa một bàn giao không được phép. Việc người nhận không phản hồi thông báo không bổ sung hồi tố sự đồng ý còn thiếu.

## 4. Bảng quyết định tại điểm giao

Bảng dưới minh họa cách biến chính sách thành các quyết định vận hành. Doanh nghiệp phải phê duyệt các lựa chọn trước khi áp dụng thực tế.

| Tình huống | Quyết định nghiệp vụ | Ghi nhận cần có |
|---|---|---|
| Cho phép nhận thay; đúng lễ tân, đúng quầy; hàng và tiền đủ điều kiện | Được bàn giao | Danh sách kiện, người/vai trò nhận, căn cứ, POD, tiền nếu có |
| Bảo vệ đề nghị nhận nhưng vận đơn chưa có căn cứ cho phép | Chưa bàn giao; yêu cầu xác nhận theo kênh được duyệt | Kết quả liên hệ, lý do đang chờ; không ghi thành công |
| Người nhận cho phép qua kênh hợp lệ nhưng dịch vụ bắt buộc giao trực tiếp | Không tự giao thay; chuyển xử lý theo thẩm quyền | Ràng buộc dịch vụ và kết quả xử lý ngoại lệ |
| Người nhận đã chỉ định anh Bình nhưng tại quầy chỉ có chị Lan | Kiểm tra chỉ định là đích danh hay theo vai trò; nếu đích danh phải được thay đổi hợp lệ | Phạm vi chỉ định, xác nhận thay đổi nếu có |
| Lễ tân từ chối ký hoặc xác nhận theo hình thức bắt buộc của dịch vụ | Không đủ điều kiện hoàn tất | Lý do thiếu bằng chứng; phương án được duyệt hoặc kết quả không giao được |
| Nhận thay được phép nhưng bảo vệ không thu xếp được COD | Chỉ giao nếu có phương thức thanh toán khác đã xác nhận hợp lệ | Trạng thái tiền thực tế; không ghi đã thu tiền mặt |
| Lễ tân chỉ nhận một trong hai kiện | Chỉ giao một phần nếu dịch vụ và phương án tiền cho phép | Kiện đã giao, kiện chưa giao, lý do và trách nhiệm giữ từng kiện |
| Bảo vệ yêu cầu để trên bàn không có người tiếp nhận | Không coi là nhận thay | Chỉ áp dụng luồng để hàng không người nhận nếu đó là dịch vụ riêng đã được phép |
| Quầy tiếp nhận nằm tại địa chỉ khác | Không tự coi là cùng điểm giao | Yêu cầu thay đổi địa điểm và phê duyệt nếu được phép |
| Ứng dụng mất mạng; tài xế không tra được chỉ định có hiệu lực | Không suy đoán đủ điều kiện | Dùng quy trình ngoại tuyến được duyệt hoặc giữ hàng/chuyển xử lý |

Hai ranh giới đặc biệt quan trọng:

- **Nhận thay có người tiếp nhận** khác với **để hàng tại một vị trí**. Ảnh kiện đặt cạnh bàn bảo vệ không chứng minh bảo vệ đã đồng ý nhận.
- **Được nhận hàng** khác với **được quyết định mọi thay đổi của vận đơn**. Một lễ tân có quyền nhận kiện không nhất thiết có quyền yêu cầu hoàn hàng hoặc miễn COD.

## 5. Trạng thái, sự kiện và trách nhiệm sau bàn giao

### 5.1. Không dùng một trạng thái để che mất nhiều chiều nghiệp vụ

Nên phân biệt ít nhất các chiều sau, dù tên trường hoặc trạng thái cụ thể có thể khác nhau giữa các hệ thống:

| Chiều theo dõi | Ví dụ giá trị | Lý do phải tách |
|---|---|---|
| Bàn giao vật lý theo kiện | Tài xế đang giữ; đã giao người nhận thay; chưa giao | Xác định hàng đang thuộc sự quản lý của ai |
| Kết quả lần giao | Thành công; giao một phần; không thành công | Phản ánh kết quả một lượt thực hiện, không xóa lịch sử |
| Xác thực nghiệp vụ | Chờ kiểm tra; hợp lệ; cần xử lý ngoại lệ | Bàn giao ngoài thực địa có thể đã xảy ra nhưng dữ liệu chưa được chấp nhận |
| Tiền COD | Chưa thu; đã thu tại điểm giao; chờ nộp; đã đối soát; lệch tiền | Thu được từ khách chưa đồng nghĩa đã nộp và đối soát xong |
| Tổng hợp vận đơn | Đang giao; giao một phần; hoàn tất giao | Chỉ được tổng hợp từ các kiện và điều kiện đóng vận đơn |

Một cấu hình minh họa có thể coi vận đơn hoàn tất giao khi mọi kiện trong phạm vi đều đã bàn giao hợp lệ, có đủ bằng chứng và đáp ứng điều kiện thanh toán tại điểm giao. Việc tài xế nộp tiền về quỹ vẫn tiếp tục ở chiều COD; không cần làm như hàng chưa giao chỉ vì tiền đang trên đường nộp.

Ngược lại, không được đóng thành công vận đơn hai kiện nếu mới có bằng chứng của một kiện. Nếu hai kiện được giao ở hai lần giao, lịch sử phải giữ hai mã lần giao và hai bộ bằng chứng, rồi mới tổng hợp vận đơn.

### 5.2. Những sự kiện cần phân biệt

```text
Đã đến điểm giao
→ Đã kiểm tra căn cứ cho phép nhận thay
→ Đã đối chiếu người nhận thay
→ Đã xác nhận điều kiện tiền cho tập kiện dự kiến giao
→ Đã bàn giao từng kiện và ghi nhận POD
→ Đã xác thực kết quả lần giao
→ Đã gửi thông báo kết quả
```

Đây là trình tự nghiệp vụ minh họa, không phải yêu cầu mọi sự kiện phải đến máy chủ đúng thứ tự hiển thị. Nếu dữ liệu đồng bộ chậm, hệ thống cần kiểm tra quan hệ giữa các sự kiện trước khi chuyển trạng thái chính thức.

Chỉ quét mã là chưa đủ để kết luận đã giao. Quét có thể phục vụ tìm kiện trên xe, chuẩn bị giao hoặc kiểm đếm. Nhật ký phải có mục đích sự kiện; mã kiện xuất hiện trong log không tự chứng minh đã đổi người giữ.

### 5.3. Ghi nhận trách nhiệm mà không suy diễn trách nhiệm pháp lý

Tại thời điểm bàn giao hợp lệ, nhật ký quản lý hàng cần cho biết tài xế đã giao kiện cho người nhận thay nào, tại điểm nào và dựa trên căn cứ nào. Nếu lễ tân sau đó báo không tìm thấy kiện, tra cứu bắt đầu từ lần bàn giao này.

Không nên viết quy tắc “cứ có chữ ký lễ tân thì đơn vị giao hàng hết mọi trách nhiệm”. Việc phân định bồi thường phụ thuộc điều khoản và quy trình giải quyết khiếu nại. Hệ thống cần bảo toàn bằng chứng, không tự kết luận pháp lý thay cho quy trình đó.

## 6. Thiết kế bằng chứng vừa đủ và có thể kiểm tra

### 6.1. Hồ sơ tối thiểu cho một lần nhận thay

| Nhóm thông tin | Nội dung điển hình | Giá trị nghiệp vụ |
|---|---|---|
| Liên kết vận chuyển | Mã vận đơn, mã kiện, mã lần giao | Không gắn bằng chứng của kiện này sang kiện khác |
| Người thực hiện | Tài xế, đơn vị thực hiện theo quyền truy cập | Xác định nguồn thao tác và người xử lý ngoại lệ |
| Người nhận thực tế | Tên hoặc định danh tối thiểu, vai trò, đơn vị/quầy | Phân biệt người nhận thay với người nhận ghi trên vận đơn |
| Căn cứ nhận thay | Loại nguồn, mã tham chiếu, người có quyền cho phép, phạm vi, hiệu lực | Chứng minh tại sao được giao cho người này |
| Chi tiết bàn giao | Tập kiện, số lượng, điểm nhận, tình trạng bất thường nếu có | Xác định hàng đã chuyển giao và phần còn lại |
| POD | Xác nhận nhận, chữ ký hoặc hình thức được dịch vụ chấp nhận | Chứng minh sự tiếp nhận đúng phạm vi |
| Thời gian và đồng bộ | Thời điểm ghi nhận tại thiết bị, thời điểm máy chủ nhận, trạng thái đồng bộ | Phân tích cập nhật chậm và dữ liệu sai thứ tự |
| COD | Số phải thu của tập kiện, số thực thu, phương thức, mã giao dịch hoặc chứng từ | Đối chiếu giao hàng với thu tiền |
| Kiểm soát thay đổi | Mã sự kiện, tham chiếu sự kiện điều chỉnh, lý do và người duyệt | Không xóa dấu vết khi sửa sai |

Không phải trường nào cũng phải do tài xế gõ tay. Dữ liệu đã có trên vận đơn nên được tham chiếu; giá trị cần lưu tại thời điểm quyết định phải đủ để giải thích tình huống ngay cả khi chỉ định về sau thay đổi.

Ảnh chỉ là một loại bằng chứng. Ảnh chụp đúng quầy có thể hỗ trợ xác định địa điểm nhưng không thay được căn cứ cho phép hoặc xác nhận đã nhận đủ kiện. Chữ ký không gắn với danh sách kiện cũng có thể gây tranh chấp về số lượng.

### 6.2. Nguyên tắc bảo vệ dữ liệu trong POD

- Chỉ thu ảnh cần thiết theo chính sách, tránh mặt người không liên quan, bảng danh sách cư dân, màn hình làm việc và nhãn kiện khác.
- Không yêu cầu người nhận thay đọc thông tin riêng tư của người nhận trên loa hoặc trước đám đông để “xác minh”.
- Không đưa ảnh giấy tờ, chữ ký đầy đủ, thông tin liên hệ riêng hoặc nội dung cuộc gọi vào thông báo phổ thông nếu không cần thiết.
- Phân quyền người tra soát, chăm sóc khách hàng và đối soát tiền theo nhu cầu công việc; không mặc nhiên cho mọi người xem toàn bộ POD.
- Có thời hạn lưu và cách truy xuất bằng chứng theo chính sách. Sự kiện kiểm toán cần bảo toàn tính truy vết nhưng không phải lý do lưu vô hạn mọi dữ liệu cá nhân.

Trong tài liệu yêu cầu hoặc bộ dữ liệu thử nghiệm, dùng tên giả, mã giả và ảnh minh họa không chứa dữ liệu thật. Việc “đủ bằng chứng” phải được mô tả bằng tiêu chí nghiệp vụ, không bằng yêu cầu thu thập càng nhiều thông tin càng tốt.

## 7. Quét trùng, cập nhật sai thứ tự và mất kết nối

Các tình huống kỹ thuật dưới đây chỉ được xét theo ảnh hưởng đến giao nhận: hàng đã giao chưa, ai đang giữ, bằng chứng có đủ không và tiền có bị ghi nhận sai không.

### 7.1. Quét trùng hoặc gửi lại thao tác hoàn tất

Phân biệt hai loại:

- **Gửi lại cùng một sự kiện:** thiết bị thử đồng bộ lại vì không nhận được phản hồi. Cùng mã sự kiện chỉ được tác động nghiệp vụ một lần.
- **Một lần quét mới cho cùng kiện:** có thể là kiểm tra lại, thao tác nhầm hoặc sự kiện thực tế khác. Không thể chỉ bỏ mọi lần quét trùng mã kiện, vì kiện có thể xuất hiện ở nhiều bước hợp lệ.

Quy tắc cần đạt: một kiện không được ghi nhận hai lần bàn giao thành công cho cùng lần giao chỉ vì tài xế chạm nút hai lần; một khoản COD không được cộng hai lần vào bảng kê. Vẫn giữ đủ dấu vết thao tác để biết vì sao có bản gửi lại hoặc quét thừa.

Nếu kiện đã bàn giao hợp lệ cho lễ tân mà một sự kiện mới yêu cầu giao cho bảo vệ khác, không tự ghi đè tên người nhận. Cần xác định đó là sửa sai, trả lại thực tế rồi bàn giao lại, hay dữ liệu xung đột. Mỗi trường hợp có cách ghi nhận riêng.

### 7.2. Cập nhật đến sai thứ tự

Ví dụ sự kiện “đã bàn giao” đến máy chủ trước tham chiếu chấp thuận nhận thay. Không được tự tạo chấp thuận hoặc coi thời điểm máy chủ nhận sau là bằng chứng chấp thuận phát sinh sau bàn giao.

Cần xét:

1. Thời điểm nghiệp vụ được ghi nhận và mức tin cậy của thời gian thiết bị.
2. Tham chiếu chấp thuận có đúng vận đơn, tập kiện, người nhận thay và khoảng hiệu lực không.
3. Có thu hồi hoặc thay đổi điều kiện trước bàn giao không.
4. Những bằng chứng bắt buộc khác đã đủ chưa.

Trong khi chưa xác minh, ghi nhận sự kiện để tra soát nhưng giữ kết quả ở trạng thái chờ hoặc ngoại lệ phù hợp. Khi dữ liệu đầy đủ và hợp lệ, mới chuyển kết quả chính thức. Không dùng “sự kiện đến sau cùng thắng” để lùi một kiện đã giao về “đang giao” chỉ vì bản cập nhật cũ tới muộn.

### 7.3. Mất kết nối tại sảnh hoặc tầng hầm

Doanh nghiệp phải chọn rõ giới hạn ngoại tuyến thay vì để tài xế tự quyết. Có thể có hai nhánh:

- **Không cho phép hoàn tất ngoại tuyến:** giữ hàng, tìm kết nối hoặc chuyển xử lý theo quy trình. Ứng dụng không được gợi ý giao xong rồi bổ sung căn cứ sau.
- **Cho phép có điều kiện:** chỉ áp dụng với phạm vi đã duyệt, căn cứ nhận thay còn đủ tin cậy, tập kiện rõ ràng, điều kiện tiền có thể xác nhận và POD có thể lưu an toàn. Trường hợp không kiểm soát được thay đổi hoặc thu hồi chấp thuận phải được loại khỏi nhánh này.

Sau bàn giao ngoại tuyến được phép, thiết bị có thể thể hiện “đã ghi nhận tại thiết bị, chờ đồng bộ”. Không hiển thị như máy chủ đã xác nhận thành công khi chưa có kết quả. Cần có danh sách bàn giao chờ đồng bộ và thời hạn chuyển xử lý nếu treo quá lâu.

Nếu tiền đã thu bằng tiền mặt rồi sự kiện bị từ chối khi đồng bộ, không xóa khoản thu khỏi sổ theo dõi. Phải giữ việc đã thu tiền và bàn giao thực tế để xử lý ngoại lệ. Từ chối một chuyển trạng thái trên hệ thống không làm kiện hàng tự quay lại xe tài xế.

### 7.4. Sửa người nhận thay đã nhập sai

Nếu tài xế chọn nhầm vai trò “bảo vệ” thay vì “lễ tân” nhưng người thực tế và bàn giao không đổi, xử lý theo quyền điều chỉnh dữ liệu và giữ lịch sử trước/sau. Nếu thay tên người nhận vì phát hiện đã giao sai người, đó không chỉ là sửa nhãn: phải mở tra soát bàn giao sai, liên hệ theo quy trình được duyệt và xác định hàng đang ở đâu.

Không cho phép sửa trực tiếp POD đã hoàn tất để làm hồ sơ có vẻ hợp lệ từ đầu. Bổ sung bằng chứng sau phải có thời điểm bổ sung, nguồn và lý do; không ghi lùi thời gian xác nhận.

## 8. Sản phẩm mẫu: hai kiện, một lễ tân và COD giao một phần

### 8.1. Dữ kiện

Tại một doanh nghiệp giao nhận giả lập:

- Đơn `DH-730`, vận đơn `VD-730`, hai kiện `K-730-A`, `K-730-B`.
- Người nhận trên vận đơn: chị An; điểm giao: quầy lễ tân của tòa nhà X.
- Chỉ định `UT-730-01` được ghi nhận qua kênh xác thực được doanh nghiệp chấp nhận: lễ tân đang trực tại quầy X được nhận hai kiện trong ngày, phải ghi rõ người nhận thực tế.
- Dịch vụ cho phép giao một phần. Phương án đã duyệt quy định COD của kiện A là `420.000 đồng`, kiện B là `180.000 đồng`, tổng `600.000 đồng`. Không có phí khác thu tại điểm giao.
- COD phải thu khi bàn giao tập kiện tương ứng. Tài xế không có quyền giảm số tiền.
- POD bắt buộc gắn với từng kiện và xác nhận của người nhận thay; ảnh quầy chỉ là bằng chứng bổ trợ.
- Trong lần giao `LG-730-02`, anh Bình là lễ tân đang trực. Anh đồng ý nhận A, nhưng từ chối B vì bao bì B bị rách. Tài xế giữ lại B.
- Tài xế thu tiền mặt `420.000 đồng` cho A, có chứng từ thu `PT-730-A`. B chưa thu tiền.

### 8.2. Nhật ký sự kiện rút gọn

| Sự kiện | Nội dung | Ý nghĩa cần suy ra |
|---|---|---|
| `EV-01` | Đối chiếu anh Bình là lễ tân trực quầy X, căn cứ `UT-730-01` | Đạt điều kiện người nhận thay trong phạm vi đã cho phép |
| `EV-02` | Quét A để chuẩn bị giao | Chưa chứng minh đã bàn giao |
| `EV-03` | Ghi nhận B bị từ chối vì bao bì rách; tài xế vẫn giữ B | B chưa giao, phải theo dõi hướng xử lý tiếp |
| `EV-04` | Thu `420.000 đồng`, tiền mặt, chứng từ `PT-730-A` | A đạt điều kiện tiền tại điểm giao; tiền đang do tài xế giữ |
| `EV-05` | Anh Bình xác nhận nhận A, POD gắn A và `LG-730-02` | Có căn cứ bàn giao vật lý của A |
| Gửi lại `EV-05` | Thiết bị chưa nhận phản hồi nên gửi lại cùng mã | Không phát sinh bàn giao mới hoặc tiền mới |

Kết quả đúng:

- A: đã giao người nhận thay hợp lệ, người nhận thực tế là anh Bình tại quầy X.
- B: chưa giao, tài xế đang giữ; lý do từ chối và tình trạng bao bì được ghi riêng. Không tự quyết định hoàn về ngay nếu quy trình còn yêu cầu phân loại ngoại lệ hoặc giao lại.
- Lần giao `LG-730-02`: giao một phần.
- Vận đơn `VD-730`: chưa hoàn tất giao toàn bộ. Đơn `DH-730` cũng không được kết luận hoàn tất chỉ từ sự kiện A.
- Tiền: đã thu tại điểm giao `420.000 đồng`; phần COD của B còn `180.000 đồng`, không phải tài xế đang thiếu thu cho phần A.
- Thông báo: nêu A đã được anh Bình, lễ tân quầy X, nhận thay; B chưa giao. Không gửi thông báo “đã nhận đủ đơn hàng”.

### 8.3. Đối chiếu bảng kê COD sau ca

Giả sử bảng kê của phần giao A ghi phải nộp `420.000 đồng`, nhưng tiền thực nhận tại quỹ chỉ có `400.000 đồng` và chưa có điều chỉnh được duyệt:

```text
Tiền thu tại điểm giao theo chứng từ: 420.000 đồng
Tiền thực nhận tại quỹ:              400.000 đồng
Chênh lệch chưa giải trình:           20.000 đồng
COD của B chưa giao:                 180.000 đồng
```

Đây là chênh lệch nộp tiền `20.000 đồng` của khoản đã thu, không phải chênh lệch `200.000 đồng` do lấy tổng COD `600.000 đồng` trừ tiền quỹ `400.000 đồng`. B chưa giao và chưa thu nên `180.000 đồng` phải ở nhóm nghĩa vụ còn mở, không gộp thành thiếu tiền của A.

Giữ nguyên bằng chứng bàn giao A nếu hợp lệ; mở ngoại lệ COD liên kết chứng từ thu, bảng kê nộp và người có trách nhiệm xử lý. Không sửa A thành “chưa giao” để làm báo cáo tiền trông cân bằng, cũng không giảm số phải nộp xuống `400.000 đồng` nếu chưa có xử lý được phê duyệt.

Nếu hệ thống chỉ có số COD tổng của vận đơn mà chưa có phương án giao một phần, tình huống này phải bị chặn trước bàn giao. Không được suy ra A thu `300.000 đồng` chỉ vì có hai kiện.

### 8.4. Bộ kết quả bàn giao và quyết định thiết kế

Hồ sơ kết quả hoàn chỉnh của lần giao `LG-730-02` phải liên kết được các phần sau, thay vì chỉ có một cờ “đã giao”:

| Thành phần đầu ra | Giá trị ghi nhận cho tình huống |
|---|---|
| Phạm vi vận chuyển | `DH-730` → `VD-730` → `K-730-A`, `K-730-B`; lần giao `LG-730-02` |
| Căn cứ và người nhận | `UT-730-01`; anh Bình, lễ tân trực quầy X; chỉ định đúng vai trò, địa điểm và thời gian |
| Kiện A | Bàn giao hợp lệ cho anh Bình; tham chiếu xác nhận tiếp nhận `EV-05` và POD của A |
| Kiện B | Chưa bàn giao; bao bì rách, lễ tân từ chối; tài xế tiếp tục giữ, chờ xử lý theo quy trình |
| Lần giao và vận đơn | Lần giao: giao một phần; vận đơn: giao một phần, chưa hoàn tất; không kết luận cả đơn đã hoàn tất |
| Thu tại điểm giao | `420.000 đồng` tiền mặt, chứng từ `PT-730-A`; không có khoản thu cho B |
| Đối soát sau ca | Phải nộp `420.000 đồng`, quỹ nhận `400.000 đồng`, lệch chưa giải trình `20.000 đồng`; COD B `180.000 đồng` còn mở riêng |
| Gửi lại và thông báo | Bản gửi lại `EV-05` không tăng số kiện hoặc tiền; thông báo nêu A đã giao lễ tân, B chưa giao |

Ba điểm phân tích thiết kế cần bảo vệ khi triển khai:

1. **Kết quả theo từng kiện trước khi tổng hợp:** A và B có thực tế khác nhau nên phải lưu riêng; nếu chỉ lưu theo vận đơn sẽ che mất người giữ B và có thể thông báo sai là nhận đủ.
2. **Liên kết căn cứ, POD và tập kiện:** `UT-730-01` cho phép nhận hai kiện nhưng POD chỉ chứng minh nhận A. Căn cứ cho phép không tự chứng minh đã nhận; không dùng POD A để đóng B.
3. **Tách thu tại điểm giao khỏi nộp quỹ:** chứng từ thu xác định tài xế đã thu `420.000 đồng`, bảng kê xác định quỹ mới nhận `400.000 đồng`. Tách hai bước giúp định vị đúng chênh lệch `20.000 đồng` mà không sửa lịch sử giao hàng.

Nhánh biên khi chỉ một kiện được nhận phải đi qua kiểm tra cho phép giao một phần và phương án COD đã duyệt. Nhánh gửi lại `EV-05` giữ một tác động nghiệp vụ duy nhất nhưng vẫn có dấu vết gửi lại; nếu nội dung cùng mã lại khác người nhận hoặc khác số tiền thì cần tra soát xung đột, không âm thầm chọn bản đến sau.

## 9. Tiêu chí nghiệm thu cho các ranh giới dễ sai

Các tiêu chí dưới đây kiểm tra kết quả vận hành, dữ liệu lưu lại và khả năng tra soát. Tên màn hình hay cách triển khai có thể khác nhưng không được làm đổi ý nghĩa nghiệp vụ.

### AC-01 — Nhận thay hợp lệ

**Cho trước:** dịch vụ cho phép nhận thay; chỉ định còn hiệu lực cho lễ tân tại quầy X; người đang nhận đối chiếu đạt; tiền và POD đủ điều kiện.

**Khi:** tài xế hoàn tất bàn giao kiện A cho lễ tân.

**Thì:** A ghi nhận đã giao người nhận thay; lưu người nhận thực tế, vai trò, điểm giao, căn cứ và lần giao; thông báo diễn đạt là giao cho lễ tân, không phải người nhận đích danh đã trực tiếp nhận.

### AC-02 — Không liên hệ được không phải là đồng ý

**Cho trước:** không có chỉ định nhận thay hợp lệ; người nhận không nghe máy; bảo vệ đề nghị nhận giúp.

**Khi:** tài xế yêu cầu hoàn tất theo hình thức nhận thay.

**Thì:** không cho ghi kết quả thành công; lưu lý do chưa đủ căn cứ và kết quả liên hệ; kiện vẫn do tài xế giữ cho đến khi có xử lý hợp lệ.

### AC-03 — Nhận thay không vượt ràng buộc dịch vụ

**Cho trước:** dịch vụ áp dụng yêu cầu giao trực tiếp, và người nhận gửi lời nhắn yêu cầu giao lễ tân nhưng chưa có thay đổi dịch vụ hợp lệ.

**Khi:** tài xế chọn người nhận thay.

**Thì:** chặn bàn giao theo nhánh này, chỉ rõ ràng buộc cần xử lý; không dùng lời nhắn để bỏ yêu cầu bắt buộc và không cho người không đúng thẩm quyền duyệt bỏ qua.

### AC-04 — Giao một phần không đóng toàn bộ vận đơn

**Cho trước:** tình huống `VD-730`, chỉ A đủ điều kiện bàn giao, B bị từ chối và còn do tài xế giữ.

**Khi:** A được giao hợp lệ và thu `420.000 đồng`.

**Thì:** A thành công; B chưa giao với lý do riêng; lần giao và vận đơn thể hiện giao một phần; không phát sinh thu COD B hoặc thông báo nhận đủ hai kiện.

### AC-05 — Không có phân bổ COD thì không tự chia

**Cho trước:** vận đơn hai kiện có COD tổng `600.000 đồng`, nhưng không có quy tắc hoặc phương án đã duyệt cho giao một phần.

**Khi:** lễ tân chỉ nhận một kiện.

**Thì:** không cho tự nhập `300.000 đồng` để hoàn tất; chuyển xử lý theo quy trình, chưa bàn giao kiện cho đến khi đủ điều kiện. Không tự sửa số COD tổng.

### AC-06 — Gửi lại không làm tăng số kiện và tiền

**Cho trước:** sự kiện bàn giao A đã được ghi nhận; thiết bị gửi lại cùng mã sự kiện.

**Khi:** máy chủ nhận bản gửi lại.

**Thì:** vẫn chỉ có một kết quả bàn giao A có hiệu lực; COD không cộng thêm `420.000 đồng`; lịch sử đủ để nhận biết bản gửi lại, không tạo POD xung đột.

### AC-07 — Dữ liệu đến muộn phải được kiểm tra đúng ý nghĩa

**Cho trước:** sự kiện bàn giao đến trước tham chiếu chỉ định; chỉ định thực tế được xác lập trước bàn giao, còn hiệu lực và đúng phạm vi.

**Khi:** chỉ định đồng bộ tới và vượt qua kiểm tra hợp lệ.

**Thì:** hệ thống có thể hoàn tất xác thực kết quả chờ theo quy tắc đã duyệt. Nếu chỉ định thực tế chỉ phát sinh sau bàn giao hoặc ngoài phạm vi, kết quả phải chuyển ngoại lệ; không lấy thời điểm đồng bộ để hợp thức hóa.

### AC-08 — Ngoại tuyến không làm mất dấu thực tế

**Cho trước:** dịch vụ cho phép hoàn tất ngoại tuyến có điều kiện, các điều kiện đều đạt; A đã được bàn giao và có POD lưu trên thiết bị.

**Khi:** chưa có mạng hoặc lần đồng bộ đầu thất bại.

**Thì:** thiết bị hiển thị chờ đồng bộ, bảo toàn POD và khoản tiền đã thu; có danh sách cần xử lý. Nếu máy chủ từ chối dữ liệu, tạo ngoại lệ liên quan thay vì tự khôi phục giả định tài xế vẫn giữ A.

### AC-09 — Chứng từ tiền và trạng thái hàng không sửa thay cho nhau

**Cho trước:** A có bàn giao hợp lệ, thu `420.000 đồng`, nhưng bảng kê nộp quỹ chỉ xác nhận `400.000 đồng`.

**Khi:** đối soát ca giao.

**Thì:** phát hiện chênh lệch `20.000 đồng`, liên kết đúng chứng từ và người xử lý; không giảm khoản phải nộp, không gộp `180.000 đồng` của B chưa giao vào thiếu nộp và không đổi A thành chưa giao.

### AC-10 — Bằng chứng không đúng phạm vi không được dùng chung

**Cho trước:** POD chỉ xác nhận lễ tân nhận A; không có xác nhận nhận B.

**Khi:** có thao tác áp cùng POD để hoàn tất cả A và B.

**Thì:** không chấp nhận B là đã giao; cho biết thiếu xác nhận đúng tập kiện. Một ảnh chụp chung quầy không tự bổ sung phần còn thiếu.

### AC-11 — Sửa sai phải còn lịch sử

**Cho trước:** kiện đã hoàn tất với người nhận thay ghi nhận sai; có yêu cầu điều chỉnh.

**Khi:** người có quyền thực hiện xử lý đã được phê duyệt.

**Thì:** giữ dữ liệu gốc, nội dung điều chỉnh, lý do, người thực hiện và thời điểm. Nếu thực tế giao sai người, phải theo luồng tra soát, không chỉ đổi tên để kết thúc vụ việc.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Giao cho bất kỳ ai mặc đồng phục tại đúng tòa nhà | Đồng nhất địa chỉ với thẩm quyền nhận; có thể giao sai người dù định vị đúng | Đối chiếu phạm vi chỉ định: “anh Nam” không bằng “lễ tân đang trực”; thiếu căn cứ thì giữ hàng, xin thay đổi hợp lệ trước bàn giao |
| 2 | Chụp kiện trên bàn rồi ghi “bảo vệ đã nhận” | Nhầm bằng chứng vị trí với sự tiếp nhận; không xác định được người giữ hàng | Chỉ ghi nhận nhận thay khi có người tiếp nhận và POD bắt buộc đúng tập kiện; nếu đã để hàng trái điều kiện thì mở ngoại lệ, không sửa ảnh để che sự việc |
| 3 | Quét một kiện rồi đóng cả vận đơn hai kiện | Chỉ có trạng thái tổng nên mất phần chưa giao; thông báo và trách nhiệm giữ hàng đều sai | Lưu A đã giao, B chưa giao và người giữ B; chỉ đóng vận đơn khi mọi kiện cùng đạt điều kiện hoàn tất |
| 4 | Tự chia COD tổng theo số kiện hoặc chấp nhận ảnh thanh toán là đã thu | Thiếu phương án tiền cho giao một phần hoặc nguồn xác nhận được duyệt; gây thiếu thu và tranh chấp | Sai: hai kiện `600.000 đồng` nên mỗi kiện `300.000 đồng`. Đúng: lấy phương án được duyệt, như A `420.000 đồng`, B `180.000 đồng`; không có phương án thì chưa giao một phần. Thanh toán từ xa chỉ được đánh dấu đạt khi nguồn được duyệt xác nhận, không dựa riêng vào ảnh chụp |
| 5 | Cộng hai lần COD khi thiết bị gửi lại sự kiện | Nhầm gửi lại với lần thu mới, làm bảng kê tăng tiền không có thực | Đối chiếu mã sự kiện, chứng từ, kiện và lần giao; cùng sự kiện chỉ tác động một lần, bản gửi lại vẫn có dấu vết; nội dung xung đột phải tra soát |
| 6 | Dùng bản cập nhật đến cuối để ghi đè kết quả hoặc tạo chấp thuận hồi tố | Nhầm thứ tự máy chủ nhận với thứ tự nghiệp vụ; có thể lùi kiện đã giao hoặc hợp thức hóa giao sai | Kiểm tra thời điểm nghiệp vụ, nguồn và phạm vi hiệu lực; thiếu dữ liệu thì chờ xác thực, chỉ định phát sinh sau bàn giao thì xử lý ngoại lệ |
| 7 | Xóa POD hoặc đổi A thành chưa giao khi thiếu tiền nộp quỹ | Trộn trạng thái hàng với COD; che mất cả bàn giao thực tế lẫn khoản tiền tài xế đã thu | Giữ POD hợp lệ; đối chiếu `420.000 - 400.000 = 20.000 đồng`, mở ngoại lệ COD, lưu người xử lý và chứng từ điều chỉnh theo quyền |
| 8 | Chụp giấy tờ và ảnh người ở sảnh để “chắc chắn có bằng chứng” | Không xác định dữ liệu tối thiểu, làm lộ dữ liệu ngoài phạm vi nhận thay | Chỉ thu trường được chính sách cho phép; tránh người không liên quan, phân quyền POD và kiểm tra thời hạn lưu; thêm ảnh không bù thiếu căn cứ nhận thay |

## Bài thực hành

Đây là bốn bài độc lập, không cộng dồn kiện hoặc tiền giữa các bài. Các điều kiện nêu trong đề là chính sách giả lập đã được phê duyệt cho bài tương ứng.

### Bài 1 — Đúng tòa nhà nhưng sai người được chỉ định

Vận đơn `VD-741` có một kiện, không thu COD. Dịch vụ cho phép nhận thay. Chỉ định đã xác thực ghi “anh Nam tại quầy lễ tân X nhận trong hôm nay”, không cho phép người khác thay anh Nam. Khi tài xế đến, anh Nam đã hết ca; chị Hương, lễ tân ca tiếp theo, đề nghị nhận và hứa chuyển lại. Chưa có xác nhận thay đổi chỉ định.

Yêu cầu:

1. Tài xế đã có đủ điều kiện bàn giao chưa?
2. Cần bổ sung thông tin hoặc xác nhận nào, qua loại kênh nào?
3. Nếu chưa có xác nhận, kiện thuộc người quản lý nào và ghi kết quả lần giao ra sao?

### Bài 2 — Đã có ảnh nhưng chưa có người tiếp nhận

Vận đơn `VD-742` có hai kiện, đã thanh toán tiền hàng. Chỉ định hợp lệ cho phép giao cho bảo vệ tại chốt X; không cho phép để hàng không người nhận. Bảo vệ rời chốt, tài xế đặt hai kiện trên bàn, chụp ảnh và quét hoàn tất. Không có xác nhận tiếp nhận.

Yêu cầu:

1. Điều kiện bắt buộc nào chưa đạt, dù tiền hàng đã thanh toán?
2. Ảnh và nhật ký quét chứng minh được điều gì, chưa chứng minh được điều gì?
3. Nếu phát hiện sau khi tài xế rời điểm, tại sao không thể chỉ xóa ảnh và đưa trạng thái về “đang giao” rồi xem như chưa có gì xảy ra?

### Bài 3 — Gửi lại sự kiện có tiền

Vận đơn `VD-743` có một kiện, COD `250.000 đồng`. Người nhận thay hợp lệ đã tiếp nhận, tài xế đã thu đủ tiền mặt và POD đầy đủ. Thiết bị gửi sự kiện `EV-743-09` hai lần vì lần đầu không nhận được phản hồi. Bảng kê cuối ca đang hiển thị tổng thu của vận đơn là `500.000 đồng`.

Yêu cầu:

1. Tổng tiền thu đúng cho ca này là bao nhiêu?
2. Cần đối chiếu những liên kết nào để xác định lỗi ghi nhận trùng thay vì giả định có lần thu thứ hai?
3. Sau điều chỉnh theo quyền được duyệt, phải bảo toàn những dấu vết nào?

### Bài 4 — Thiết kế kết quả khi ngoại tuyến và sự kiện đến sai thứ tự

Vận đơn `VD-744`, kiện `K-744-A`, lần giao `LG-744-01` đã thanh toán, không thu COD. Chính sách giả lập cho phép ngoại tuyến nếu thiết bị đã lưu căn cứ được xác thực, kiểm soát được hiệu lực/thu hồi và có POD đủ điều kiện. Trong bài này các kiểm soát đó đều đạt: chỉ định `UT-744-01` được lập lúc 09:00 ngày N, cho lễ tân trực quầy Y nhận trong ngày N; không bị thu hồi hoặc thay đổi. Dữ liệu thời gian nghiệp vụ đã được kiểm chứng là tin cậy. Chị Lan là lễ tân trực quầy Y, được đối chiếu đạt và đồng ý nhận.

Tài xế mất mạng, bàn giao A và ghi đủ POD lúc 10:05. Máy chủ nhận các dữ liệu theo thứ tự:

| Máy chủ nhận | Dữ liệu đến | Thời điểm nghiệp vụ |
|---|---|---|
| 10:20 | Sự kiện bàn giao A, tham chiếu `UT-744-01` và POD đầy đủ; máy chủ chưa có dữ liệu chỉ định để kiểm tra | 10:05 |
| 10:22 | Hồ sơ chỉ định `UT-744-01` hợp lệ, đúng phạm vi | 09:00 |
| 10:23 | Bản cập nhật cũ “đang giao”, không phải điều chỉnh hay thu hồi | 09:30 |

Quy tắc đã duyệt: máy chủ chỉ công nhận giao hợp lệ sau khi kiểm tra đủ căn cứ và POD; không cho bản cập nhật cũ ghi đè sự kiện bàn giao hợp lệ. Chưa có thông báo kết quả chính thức trước khi xác thực hoàn tất.

Yêu cầu:

1. Lập bảng ba dòng cho trạng thái xác thực, người giữ A theo thực tế và kết quả vận đơn ở mỗi thời điểm máy chủ nhận dữ liệu.
2. Viết hai tiêu chí nghiệm thu Cho trước–Khi–Thì: một cho dữ liệu chỉ định đến muộn và một cho bản cập nhật cũ đến sau.
3. Nêu nội dung thông báo đúng sau xác thực, dữ liệu POD tối thiểu để tra soát và cách xử lý nếu máy chủ không thể kiểm chứng thời gian/hiệu lực như giả định của đề.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1:** (1) Chưa đủ điều kiện vì chỉ định là đích danh, không phải mọi lễ tân. (2) Cần thay đổi hợp lệ từ chủ thể có quyền qua kênh được phê duyệt, xác định chị Hương hoặc vai trò được nhận, phạm vi kiện và hiệu lực trước bàn giao. (3) Nếu không có, tài xế tiếp tục giữ kiện và ghi chờ xử lý hoặc không thành công theo quy tắc thời gian của dịch vụ; không ghi giao thành công chỉ vì chị Hương cùng vai trò.

**Bài 2:** (1) Chưa có người nhận thay thực tế và thiếu xác nhận tiếp nhận bắt buộc; đã thanh toán chỉ giải quyết điều kiện tiền. (2) Ảnh hỗ trợ chứng minh kiện từng được đặt ở vị trí đó; quét hỗ trợ biết có thao tác nhưng không chứng minh bảo vệ đã nhận hoặc giữ đủ hai kiện. (3) Cần xử lý như ngoại lệ bàn giao và xác minh vị trí hàng theo quy trình, giữ nguyên sự kiện thực tế. Đổi trạng thái không làm hàng trở lại quyền quản lý vật lý của tài xế; xóa dấu vết sẽ làm khó tra soát.

**Bài 3:** (1) Số thu đúng là `250.000 đồng`, không phải `500.000 đồng`, vì chỉ có một lần thu và một lần bàn giao. (2) Đối chiếu cùng mã `EV-743-09`, vận đơn, kiện, lần giao, chứng từ thu và POD; kiểm tra xem có sự kiện thu thứ hai thực sự hay không. (3) Khi sửa ghi nhận trùng, giữ sự kiện gốc, dấu vết gửi lại, bút toán hoặc chứng từ điều chỉnh và phê duyệt cần thiết; không xóa không dấu vết để ép tổng đúng.

**Bài 4:** (1) Bảng kết quả cần tách thực tế hàng khỏi sự chấp nhận của máy chủ:

| Mốc nhận dữ liệu | Xác thực nghiệp vụ | Người giữ A theo thực tế đã khai báo | Kết quả vận đơn |
|---|---|---|---|
| 10:20 | Chờ kiểm tra chỉ định, chưa công nhận giao hợp lệ | Chị Lan tại quầy Y theo POD, không phải tài xế | Chờ xác thực kết quả giao; chưa công bố hoàn tất chính thức |
| 10:22 | Hợp lệ sau khi kiểm tra đúng phạm vi và hiệu lực | Chị Lan tại quầy Y | Hoàn tất giao vì vận đơn chỉ có A, không còn nghĩa vụ COD tại điểm giao |
| 10:23 | Vẫn hợp lệ | Chị Lan tại quầy Y | Vẫn hoàn tất; lưu dấu vết bản cập nhật cũ, không lùi về đang giao |

(2) Hai tiêu chí mẫu: **Cho trước** bản bàn giao lúc 10:05 đang chờ căn cứ; **Khi** chỉ định lập 09:00 đến lúc 10:22 và được kiểm tra hợp lệ; **Thì** công nhận giao A một lần, giữ thời điểm nghiệp vụ 10:05. **Cho trước** A đã giao hợp lệ; **Khi** bản “đang giao” của 09:30 đến lúc 10:23; **Thì** không lùi trạng thái, vẫn giữ lịch sử nhận dữ liệu. Hai mốc máy chủ không thay được thứ tự sự việc.

(3) Thông báo: “Kiện K-744-A đã bàn giao cho chị Lan, lễ tân quầy Y”; không nói người nhận đích danh đã trực tiếp nhận và không kèm ảnh chữ ký hay thông tin riêng ngoài nhu cầu. Hồ sơ gồm kiện, vận đơn, lần giao, người/vai trò/điểm nhận, `UT-744-01`, POD, mã sự kiện và hai thời điểm ghi nhận/đồng bộ. Nếu không kiểm chứng được hiệu lực hoặc thời gian thì tiếp tục chờ hoặc mở ngoại lệ có người xử lý; giữ dấu vết bàn giao thực tế, không tự tạo chấp thuận hồi tố hoặc giả định hàng trở lại xe.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng ở quầy lễ tân không đủ để thay một người được chỉ định đích danh?
2. Căn cứ cho phép nhận hai kiện và POD chỉ ghi nhận một kiện khác nhau về giá trị chứng minh như thế nào?
3. Một người được nhận thay có mặc nhiên được giảm COD, đổi địa chỉ hoặc yêu cầu hoàn hàng không? Vì sao?
4. Khác biệt nghiệp vụ giữa gửi lại cùng sự kiện và một lần quét mới cho cùng kiện là gì?
5. Vì sao thời điểm máy chủ nhận dữ liệu không đủ để xác định chấp thuận có trước bàn giao?
6. Thu đủ tiền tại điểm giao nhưng nộp thiếu quỹ có làm POD hợp lệ mất hiệu lực không? Cần tách những gì?
7. Khi mất kết nối và không kiểm soát được việc thu hồi chỉ định, tại sao không nên giao trước rồi bổ sung dữ liệu sau?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–7</summary>

1. Chỉ định đích danh giới hạn đúng người, không phải mọi người cùng vai trò. Người khác cần thay đổi hợp lệ trước bàn giao để không vượt phạm vi cho phép.
2. Căn cứ cho phép xác định điều được phép làm; POD xác định điều thực tế đã xảy ra. Được phép nhận hai kiện không chứng minh đã nhận hai, nên kiện thiếu POD vẫn chưa thể công nhận đã giao.
3. Không. Quyền tiếp nhận hàng không bao gồm mọi quyền định đoạt vận đơn; từng thay đổi về tiền, địa điểm hoặc luồng hoàn cần căn cứ và thẩm quyền riêng.
4. Gửi lại cùng sự kiện là thử chuyển lại một nghiệp vụ đã ghi, không tạo thêm lần giao hay khoản thu. Quét mới có thể phục vụ một bước hợp lệ khác, vì vậy phải xét mục đích, lần giao và bằng chứng trước khi kết luận trùng.
5. Đồng bộ có thể chậm hoặc sai thứ tự. Cần xét thời điểm nghiệp vụ đáng tin cậy, phạm vi, hiệu lực và thu hồi của chỉ định; dữ liệu đến muộn không đồng nghĩa chấp thuận muộn, cũng không tự chứng minh chấp thuận đúng lúc.
6. Không tự làm mất hiệu lực bằng chứng giao nếu bàn giao vẫn hợp lệ. Phải tách thu từ người trả, nộp về quỹ và đối soát; mở chênh lệch tiền có chứng từ và người xử lý thay vì đổi trạng thái hàng để cân tiền.
7. Không có căn cứ chắc chắn rằng chỉ định còn hiệu lực tại bàn giao. Chỉ đi nhánh ngoại tuyến khi đủ điều kiện đã duyệt; nếu chưa giao thì giữ hàng/chuyển xử lý, còn đã giao thì bảo toàn thực tế và mở ngoại lệ chứ không hợp thức hóa hồi tố.

</details>

## Checklist nghiệm thu

Trước khi đưa quy trình nhận thay vào vận hành, kiểm tra mỗi điều kiện bằng dữ liệu mẫu và kết quả mong đợi:

- [ ] Danh sách dịch vụ phân rõ cho phép nhận thay hay bắt buộc giao trực tiếp; ca bị cấm không thể hoàn tất bằng lời nhắn thường.
- [ ] Chỉ định thể hiện chủ thể có quyền, theo tên hay vai trò, tập kiện, hiệu lực và thu hồi; đổi ca lễ tân không tự thay người được chỉ định đích danh.
- [ ] Điểm tiếp nhận được xác định rõ; chuyển từ quầy ra cổng hoặc sang địa chỉ khác kích hoạt kiểm tra thay đổi điểm giao.
- [ ] Từng kiện có kết quả, người giữ và lý do riêng; chỉ giao A không đóng toàn bộ vận đơn A/B hoặc đơn hàng.
- [ ] Giao một phần chỉ được hoàn tất khi dịch vụ cho phép và có phương án COD được duyệt; không tự chia tiền theo số kiện.
- [ ] POD liên kết đúng kiện, lần giao, người nhận thực tế và căn cứ; ảnh vị trí đơn lẻ không được chấp nhận thay xác nhận tiếp nhận bắt buộc.
- [ ] Ca gửi lại cùng mã sự kiện chỉ tác động một lần lên kết quả và bảng kê; nội dung cùng mã bị xung đột được chuyển tra soát.
- [ ] Ca sự kiện đến sai thứ tự được xác thực theo thời điểm nghiệp vụ, không dùng bản đến cuối để lùi trạng thái hoặc tạo chấp thuận hồi tố.
- [ ] Nhánh ngoại tuyến có giới hạn, kiểm tra thu hồi và danh sách chờ đồng bộ; dữ liệu bị từ chối không xóa dấu vết hàng đã giao, tiền đã thu.
- [ ] Bảng kê tách tiền đã thu, phải nộp, thực nộp và COD phần chưa giao; lệch tiền có người xử lý, không sửa trạng thái hàng để cân tiền.
- [ ] Sửa POD hoặc người nhận có quyền, lý do, dữ liệu trước/sau và thời điểm; giao sai người kích hoạt tra soát chứ không chỉ đổi tên.
- [ ] Thông báo mô tả đúng người nhận thay và tập kiện; POD được phân quyền, chỉ thu dữ liệu cần thiết và có thời hạn lưu đã duyệt.

## Tổng kết

Mấu chốt không phải là thêm một lựa chọn “giao lễ tân” vào ứng dụng. Đó là thiết kế một lần bàn giao có căn cứ, đúng phạm vi, có thể chứng minh và đối chiếu được. Người phân tích nghiệp vụ cần lần theo **kiện nào đã chuyển cho ai, được ai cho phép, tiền nào đã thu và bằng chứng nào xác nhận**, thay vì chỉ nhìn trạng thái “giao thành công” của vận đơn.

## Tài liệu tham khảo

1. [USPS Postal Explorer — Domestic Mail Manual, mục 508 “Recipient Services”](https://pe.usps.com/). Tra các điều kiện phát thư, người nhận và người đại diện được phép trong dịch vụ USPS để đối chiếu cách mô tả thẩm quyền nhận; không áp dụng nguyên xi sang doanh nghiệp khác.
2. [UPS — thông tin dịch vụ giao hàng, chữ ký và UPS My Choice](https://www.ups.com/). Tra điều kiện chữ ký và lựa chọn chỉ dẫn giao của đúng thị trường, gói dịch vụ; dùng để kiểm tra vì sao chỉ dẫn người nhận không mặc nhiên vượt hạn chế của dịch vụ.
3. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis). Tra cách mô tả sự kiện chuỗi cung ứng theo đối tượng, thời gian, địa điểm và bối cảnh; hỗ trợ thiết kế nhật ký bàn giao có thể truy vết, không thay thế căn cứ cho phép nhận thay hoặc chính sách COD.

Hai nguồn hãng vận chuyển được dẫn ở cổng chính thức để tra phiên bản và thị trường phù hợp. Các quy tắc, số tiền và tiêu chí nghiệm thu trong bài là mô hình học tập giả lập, không khẳng định chính sách hiện hành chung của các hãng hoặc kết luận trách nhiệm pháp lý.
