# Thu tiền trước, trong hoặc sau bàn giao theo quy tắc dịch vụ

> **Trọng tâm bài học:** Xác định điều kiện được bàn giao theo cơ chế thu trước, thu tại điểm nhận hoặc trả sau, rồi nối đúng các kiện thực nhận với nghĩa vụ tiền và bằng chứng tương ứng. **Nguyên tắc cốt lõi:** Trạng thái hàng, thanh toán của người nhận và quyết toán tiền tài xế phải được kiểm chứng riêng; không dùng một lần quét mã hay một nhãn “hoàn tất” để thay cho cả ba.

## Mục tiêu học tập

- Phân biệt nghĩa vụ thanh toán của đơn hàng, vận đơn, kiện hàng và từng lần giao.
- Lập bảng quyết định cho phép bàn giao theo ba cơ chế thu tiền, kể cả giao một phần và trả sau được duyệt.
- Tính số COD, cước, tiền đã phân bổ và tiền mặt tài xế phải nộp trong một lần giao nhiều phương thức.
- Kiểm chứng quy tắc chuyển trạng thái bằng nhật ký quét mã, POD, xác nhận tiền và bảng kê thu hộ.
- Viết tiêu chí nghiệm thu cho quét trùng, cập nhật sai thứ tự, mất kết nối và chênh lệch tiền nộp mà không sửa sai lịch sử khách đã trả.

Trong giao hàng chặng cuối, câu hỏi “đã thu tiền chưa?” không thể thay thế câu hỏi “được phép giao hàng chưa?”. Một khoản thanh toán có thể đã được xác nhận nhưng kiện chưa đến người nhận; một kiện có thể được bàn giao đúng quy tắc trả sau dù chưa đến hạn thanh toán. Ngược lại, tài xế đã thu tiền không đồng nghĩa doanh nghiệp đã nhận đủ tiền tài xế phải nộp.

Bài học này phân tích mối liên hệ giữa quyền bàn giao, nghĩa vụ thanh toán và chứng cứ vận hành. Các tên, mã và số tiền bên dưới là dữ liệu minh họa, không đại diện cho chính sách của một hãng vận chuyển. Quy tắc thực tế phải lấy từ dịch vụ đã thỏa thuận; không suy ra quyền giao trước hoặc quyền đòi tiền chỉ từ khả năng thao tác của ứng dụng.

## 1. Xác định đúng thứ được giao và khoản phải thu

### 1.1. Bốn đối tượng không được dùng thay nhau

| Đối tượng | Vai trò trong quyết định thu tiền và giao hàng |
|---|---|
| Đơn hàng | Cam kết mua bán của người mua với người bán, có thể gồm nhiều mặt hàng và nhiều đợt giao. Tổng tiền đơn không mặc nhiên là số tiền tài xế được thu. |
| Kiện hàng | Đơn vị hàng vật lý có mã nhận diện, được quét và bàn giao. Một kiện có thể chứa nhiều mặt hàng; không được tự coi số kiện bằng số sản phẩm. |
| Vận đơn | Hồ sơ dịch vụ vận chuyển, chỉ ra bên trả cước, khoản được thu hộ, điều kiện giao và phạm vi các kiện được quản lý theo mô hình của hệ thống. |
| Lần giao | Một lượt thực hiện tại người nhận, có thời điểm, người thực hiện, các kiện được đề nghị bàn giao và kết quả riêng. Giao lại phải có lần giao mới, không xóa lịch sử lần trước. |

Một đơn hàng có thể sinh nhiều vận đơn; một vận đơn có thể quản lý một hoặc nhiều kiện tùy mô hình dịch vụ. BA phải ghi rõ mô hình đang phân tích thay vì mặc định mọi bên đều dùng cùng cách đánh số.

Nếu vận đơn quản lý ba kiện mà chỉ cho giao nguyên bộ, không được tự chia khoản thu cho từng kiện. Nếu dịch vụ cho giao một phần, cần có phân bổ được người có thẩm quyền xác nhận trước khi quyết định thu và giao phần đó. Phép chia đều tổng tiền theo số kiện chỉ hợp lệ khi chính quy tắc dịch vụ quy định như vậy.

### 1.2. Tách các khoản tiền trước khi thiết kế trạng thái

Ít nhất phải phân biệt:

- **Tiền hàng thu hộ (COD):** khoản doanh nghiệp vận chuyển được chỉ định thu thay người bán hoặc bên được ủy quyền.
- **Cước và phí người nhận phải trả:** chỉ gồm các khoản thuộc trách nhiệm người nhận theo dịch vụ và điều chỉnh đã duyệt.
- **Khoản đã thanh toán hợp lệ:** đã có nguồn xác nhận tin cậy và đã phân bổ cho đúng nghĩa vụ, không chỉ là ảnh chụp của người nhận.
- **Tiền tài xế đang giữ:** tiền đã nhận thực tế, chưa nộp hoặc chưa được xác nhận nộp cho doanh nghiệp.
- **Công nợ được cho phép:** khoản được phép thanh toán sau khi giao theo thỏa thuận; không phải cách đặt tên lại cho việc quên thu tiền.
- **Khoản phải hoàn:** nghĩa vụ hoàn tiền đã được chấp thuận, cần theo dõi riêng với trạng thái hoàn thành thực tế.

Trong một phạm vi bàn giao đã xác định, có thể dùng công thức:

```text
Nghĩa vụ thanh toán cho phạm vi giao
  = COD được phép thu cho phần hàng này
  + cước/phí người nhận chịu cho phần hàng này
  + điều chỉnh tăng đã được duyệt
  - điều chỉnh giảm đã được duyệt

Còn phải thanh toán trước khi chốt lần giao
  = nghĩa vụ thanh toán cho phạm vi giao
  - khoản thanh toán hợp lệ đã phân bổ vào nghĩa vụ đó
```

Công thức thứ hai phục vụ dịch vụ yêu cầu thanh toán trước hoặc trong bàn giao. Với dịch vụ trả sau, khoản chưa thanh toán có thể được chuyển thành công nợ hợp lệ nếu đủ điều kiện, chứ không tự động ngăn giao. Cần chặn phân bổ vượt nghĩa vụ; tiền nhận thừa phải vào quy trình trả lại hoặc xử lý tiền thừa, không âm thầm làm số còn phải thu thành số âm.

**Điểm kiểm tra quan trọng:** một khoản trả trước cho người bán chỉ làm giảm số tài xế phải thu khi thông tin cập nhật hợp lệ đã đến được hồ sơ thu tiền có hiệu lực. Người nhận nói “tôi trả rồi” là một yêu cầu xác minh, không phải bản thân xác nhận thanh toán.

## 2. Ba thời điểm thu tiền và điều kiện bàn giao tương ứng

“Trước, trong, sau” là quan hệ với sự kiện chuyển quyền giữ hàng, không phải chỉ là ba màn hình trong ứng dụng.

| Cơ chế | Thời điểm và điều kiện điển hình | Tài xế phải biết trước khi giao | Rủi ro cần chặn |
|---|---|---|---|
| Thu trước bàn giao | Khoản bắt buộc đã được xác nhận trước khi trao hàng, có thể trước cả khi tài xế đến | Đã thanh toán khoản nào, còn khoản nào, có cho giao phần hàng này không | Thu lại tiền hàng đã trả; tin ảnh chuyển khoản không khớp |
| Thu trong quá trình bàn giao | Hai bên kiểm tra phạm vi giao và chốt thanh toán tại điểm nhận, trước khi tài xế rời quyền kiểm soát hàng theo quy trình | Số tiền chính xác, phương thức cho phép, mức chứng cứ tối thiểu và cách xác nhận tiền | Chốt giao thành công trước khi đủ tiền hoặc đủ chứng cứ |
| Thu sau bàn giao | Người có nghĩa vụ được giao trước theo điều khoản công nợ, kỳ thanh toán hoặc dịch vụ hậu kiểm đã duyệt | Chủ thể chịu nợ, căn cứ cho phép, hạn mức, hạn trả và bộ phận tiếp quản | Tài xế tự cho nợ hoặc biến một khoản thu thiếu thành công nợ hợp lệ |

Sơ đồ sau mô tả cổng quyết định bàn giao bình thường. Nhánh chờ không cho phép trao thêm hàng; nếu việc trao hàng đã xảy ra trái điều kiện, phải giữ sự thật và mở ngoại lệ thay vì sửa POD để hợp thức hóa.

```mermaid
flowchart TD
    A["Mở lần giao và quét nhận diện kiện"] --> B["Chốt phạm vi nhận và phiên bản nghĩa vụ"]
    B --> C{"Cơ chế dịch vụ có hiệu lực?"}
    C -->|"Thu trước hoặc trong bàn giao"| D["Xác minh và phân bổ tiền cho đúng phạm vi"]
    D --> E{"Đủ tiền hợp lệ theo điều kiện giao?"}
    E -->|"Không"| F["Chờ xác minh hoặc điều phối xử lý; chưa trao hàng"]
    E -->|"Có"| G["Bàn giao và ghi POD đúng kiện thực nhận"]
    C -->|"Thu sau bàn giao"| H["Kiểm tra chủ thể, điều khoản và giữ chỗ hạn mức"]
    H --> I{"Đủ quyền trả sau?"}
    I -->|"Không"| F
    I -->|"Có"| G
    G --> J["Chốt kết quả hàng; ghi khoản đã thu hoặc công nợ hợp lệ"]
    J --> K["Lập bảng kê tách COD, cước, kênh thu và người giữ tiền"]
    K --> L["Đối soát khoản nộp và chuyển xử lý chênh lệch"]
```

### 2.1. Thu trước bàn giao

Quy trình không kết thúc ở bước hiển thị chữ “đã trả”. Cần kiểm tra:

1. Xác nhận tiền đến từ nguồn nào và có gắn được với đúng nghĩa vụ không?
2. Khoản đó thanh toán cho tiền hàng, cước, hay cả hai?
3. Khoản tiền áp dụng cho kiện nào, vận đơn nào, hay toàn đơn hàng?
4. Có điều chỉnh, hủy hoặc hoàn tiền nào làm thay đổi hiệu lực không?
5. Tài xế đang xem phiên bản yêu cầu thu nào?

Ví dụ: người bán xác nhận đã nhận đủ tiền hàng, còn người nhận phải trả 25.000 đồng cước. Nhãn “đơn đã thanh toán” không đủ; màn hình giao phải thể hiện rõ “COD: 0 đồng; cước phải thu: 25.000 đồng”. Nếu tài xế thu lại tiền hàng, lỗi nằm ở nghĩa vụ được trình bày hoặc kiểm soát phân bổ, không thể giải quyết chỉ bằng đổi nhãn trạng thái.

Một xác nhận trả trước hợp lệ cũng không thay thế bằng chứng giao hàng. Chưa giao thì hàng vẫn phải được kiểm soát theo vị trí và người đang giữ hàng.

### 2.2. Thu trong bàn giao

Tại điểm nhận, cần xác nhận phạm vi thực nhận trước khi chốt số tiền. Luồng thông thường là:

```text
Nhận diện vận đơn và các kiện đang mang đến
→ xác nhận người nhận đủ điều kiện nhận
→ xác định kiện được nhận, kiện từ chối, điều kiện kiểm tra hàng
→ lấy nghĩa vụ thanh toán có hiệu lực cho đúng phạm vi
→ nhận và xác minh tiền theo phương thức được phép
→ ghi bằng chứng bàn giao cho các kiện thực nhận
→ chốt kết quả lần giao
```

Thứ tự chi tiết của kiểm hàng, ký nhận và nhận tiền có thể khác giữa dịch vụ. BA phải mô tả mốc nào chỉ là chuẩn bị, mốc nào có nghĩa tài xế không còn giữ hàng. Nếu dịch vụ yêu cầu đủ tiền trước khi trao hàng thì việc đã có chữ ký nháp hoặc đã quét mã không được làm mất điều kiện này.

Nếu khách đưa tiền mặt lớn hơn số phải thu, phải xác định số tiền đã nhận, tiền thừa trả lại và số thu ròng. Ví dụ nghĩa vụ 185.000 đồng, nhận 200.000 đồng, trả lại 15.000 đồng thì số thu ròng là 185.000 đồng. Không ghi 200.000 đồng là COD và cũng không ghi khoản trả tiền thừa là hoàn tiền sau giao.

### 2.3. Thu sau bàn giao

Trả sau cần một quyết định cho phép có thể kiểm tra được, chẳng hạn hợp đồng khách hàng doanh nghiệp còn hiệu lực, tài khoản được cấp công nợ và hạn mức khả dụng đáp ứng lần giao. Quy trình cần nêu rõ tình huống nào kiểm tra hạn mức tại thời điểm lên tuyến, tình huống nào phải kiểm tra lại trước bàn giao, và cách giữ chỗ hạn mức để nhiều lần giao đồng thời không cùng dùng một phần hạn mức.

Khi giao theo cơ chế này, hệ thống cần ghi:

- Ai là bên phải trả và tài khoản công nợ nào nhận nghĩa vụ.
- Mã điều khoản hoặc phê duyệt cho phép giao trước.
- Giá trị, loại tiền, hạn thanh toán và căn cứ tính hạn.
- Các kiện và bằng chứng bàn giao làm căn cứ ghi nhận nghĩa vụ.
- Bộ phận tiếp nhận theo dõi thu nợ, nhắc thanh toán và xử lý tranh chấp.

Không được chỉ đổi vận đơn sang “đã giao” rồi để khoản tiền không có người theo dõi. Nếu công nợ chưa tạo được vì lỗi kết nối, phải có hồ sơ chờ tiếp nhận và chủ sở hữu xử lý; không được coi khoản phải thu đã biến mất.

Cần phân biệt hai sự kiện rất hay bị gọi chung là “thu sau”: **người nhận trả tiền sau khi đã nhận hàng** và **tài xế nộp lại tiền đã thu sau khi hoàn thành tuyến**. Sự kiện thứ hai không phải một hình thức cho người nhận công nợ.

## 3. Xây dựng bảng quyết định đủ dùng cho vận hành

Trước khi viết yêu cầu màn hình, BA cần thống nhất bảng quyết định giữa bộ phận sản phẩm dịch vụ, giao nhận, chăm sóc khách hàng và đối soát. Mỗi quy tắc phải có phạm vi và người chịu trách nhiệm giải thích khi phát sinh ngoại lệ.

Một ví dụ chính sách minh họa:

| Điều kiện quan sát được | Quyết định với hàng | Quyết định với tiền | Trách nhiệm tiếp theo |
|---|---|---|---|
| Nghĩa vụ trước giao bằng 0, phạm vi giao hợp lệ | Cho bàn giao sau khi đủ bằng chứng | Không tạo khoản thu mới | Tài xế chốt lần giao |
| Cần thu tại điểm nhận, tiền đã xác nhận đủ | Cho bàn giao đúng các kiện đã tính tiền | Ghi nhận khoản thu và bên đang giữ tiền | Tài xế, đối soát |
| Người nhận chỉ đưa một phần tiền, dịch vụ không cho trả thiếu | Chưa chốt giao thành công | Không phân bổ số tiền thiếu thành “đã đủ”; xử lý tiền đã nhận theo quy trình | Tài xế xin hướng xử lý, điều phối tiếp nhận |
| Được giao một phần, có phân bổ giá trị được duyệt | Chỉ giao phần đáp ứng điều kiện | Tính lại nghĩa vụ đúng phần giao | Điều phối quản lý các kiện còn lại |
| Người nhận có điều khoản trả sau còn hiệu lực, đủ hạn mức | Cho giao theo điều khoản | Tạo công nợ, không tạo khoản thu tiền mặt giả | Bộ phận công nợ |
| Người nhận đề nghị “mai trả”, không có quyền trả sau | Không tự cho giao trước | Giữ nguyên nghĩa vụ chưa thanh toán | Điều phối xử lý theo dịch vụ |
| Chỉ có ảnh chuyển khoản, chưa xác minh nguồn | Chưa coi điều kiện tiền đã hoàn tất | Đánh dấu đang xác minh, không ghi là tiền xác nhận | Đầu mối xác minh thanh toán |
| Có xác nhận tiền nhưng cập nhật giao hàng lỗi | Giữ nguyên sự thật về tiền đã nhận | Không thu lại; tra cứu trạng thái lần giao | Tài xế và bộ phận hỗ trợ |

Một quyết định ngoại lệ phải có người phê duyệt đúng thẩm quyền, lý do, phạm vi hàng, phạm vi tiền và thời hạn hiệu lực. Phê duyệt chỉ cho đổi người nhận không đồng nghĩa được miễn thu tiền; phê duyệt giao một phần không mặc nhiên cho giảm cước hay giảm giá hàng.

## 4. Quản lý trạng thái trên ba trục độc lập

Thiết kế chỉ có một trạng thái “hoàn tất” sẽ che mất trách nhiệm. Có thể dùng ba trục sau; tên mã trạng thái cụ thể tùy hệ thống.

| Trục | Ví dụ trạng thái | Không được suy ra |
|---|---|---|
| Hàng và bàn giao | Đang giao; đã giao một phần; đã giao đủ; chưa giao; đang hoàn | Đã giao không tự động có nghĩa đã thu đủ |
| Nghĩa vụ của bên phải trả | Chưa thanh toán; thanh toán một phần; đã thanh toán; công nợ chưa đến hạn; quá hạn; chờ hoàn; đã hoàn | Đã thanh toán không tự động có nghĩa hàng đã giao |
| Quyết toán tiền trong mạng lưới | Tài xế đang giữ; đã nộp chờ kiểm đếm; đã đối soát; chênh lệch chờ xử lý; đã chuyển trả bên thụ hưởng | Tài xế đã thu không tự động có nghĩa doanh nghiệp đã nhận hoặc đã trả người bán |

Có thể cần trạng thái phụ “đang xác minh” cho khoản thanh toán hoặc “chờ đồng bộ” cho kết quả thiết bị. Trạng thái phụ phải chỉ ra việc gì còn chưa chắc chắn và ai có trách nhiệm xử lý, không trở thành nơi treo hồ sơ vô thời hạn.

### Các bất biến nghiệp vụ nên đưa vào yêu cầu

- Một kiện chỉ được chốt bàn giao một lần trong cùng phạm vi nghĩa vụ; giao lại, đổi trả hoặc điều chỉnh phải có quan hệ sự kiện rõ ràng.
- Một giao dịch tiền chỉ được tính một lần, dù có nhiều thông báo hoặc nhiều lần quét.
- Tổng phân bổ hợp lệ của một giao dịch không vượt giá trị giao dịch đó.
- Chỉ các kiện nằm trong phạm vi giao được phê duyệt mới được dùng để tính khoản phải thu lần này.
- Dịch vụ thu trước hoặc trong bàn giao không được chốt giao bình thường khi điều kiện thanh toán chưa đạt. Trường hợp ngoại lệ đã xảy ra phải được ghi nhận là ngoại lệ, không sửa giả lịch sử để làm nó có vẻ đúng quy trình.
- Dịch vụ trả sau phải có công nợ hợp lệ hoặc hồ sơ chờ tiếp nhận được kiểm soát, không có trạng thái “đã thanh toán” giả.
- Thiếu tiền tài xế nộp không làm người nhận trở lại trạng thái chưa trả nếu người nhận đã trả đủ và có bằng chứng hợp lệ.
- Hoàn hàng và hoàn tiền là hai luồng có liên hệ nhưng không tự hoàn thành thay nhau.

Các bất biến này là tiêu chí kiểm tra xuyên suốt, không phải yêu cầu gộp mọi thao tác thành một giao dịch kỹ thuật duy nhất. Nếu cập nhật hàng và tiền xảy ra qua các bước khác nhau, cần biết cách phát hiện và xử lý trạng thái dở dang.

## 5. Bằng chứng nào chứng minh việc gì?

### 5.1. Bộ bằng chứng tối thiểu theo từng sự kiện

| Bằng chứng | Nội dung cần liên kết | Điều nó chứng minh | Giới hạn |
|---|---|---|---|
| Nhật ký quét mã kiện | Mã kiện, vận đơn, lần giao, tác nhân, loại sự kiện, thời điểm | Kiện được thao tác trong một ngữ cảnh cụ thể | Quét mã không chứng minh đã nhận tiền hoặc người nhận đã giữ hàng |
| Bằng chứng giao hàng (POD) | Các kiện thực nhận, người nhận theo chính sách, thời điểm, kết quả, xác nhận nhận | Phạm vi bàn giao đã xảy ra | Không thay cho xác nhận chuyển khoản nếu POD không chứa xác nhận tiền từ nguồn hợp lệ |
| Bản ghi thu tiền | Nghĩa vụ, phương thức, số tiền, người thu/nguồn xác nhận, mã tham chiếu | Khoản tiền đã được ghi nhận ở đâu và cho nghĩa vụ nào | Một bản nhập tay chưa kiểm soát không luôn đủ chứng minh tiền đã đến tài khoản |
| Bảng kê thu hộ | Vận đơn, lần giao, COD, phí tách riêng, kênh thu, người giữ tiền, khoản đã nộp | Cơ sở tổng hợp và đối soát trách nhiệm tiền | Tổng bảng kê khớp chưa chắc từng vận đơn khớp |
| Xác nhận nộp tiền | Người nộp, người nhận hoặc nguồn xác nhận ngân hàng, số tiền, bảng kê liên quan | Tiền đã chuyển từ người giữ sang đầu mối tiếp nhận | Không tự chứng minh tất cả nghĩa vụ của khách đã được phân bổ đúng |

Với tiền mặt, quy trình phải chỉ ra ai kiểm đếm tại thời điểm thu và tại thời điểm nộp; với thanh toán điện tử, phải chỉ ra nguồn xác nhận và tham chiếu giao dịch duy nhất. Nếu cho phép nhiều phương thức cho một lần giao, mỗi phần tiền có bản ghi riêng và được tổng hợp vào cùng phạm vi nghĩa vụ.

### 5.2. Tránh thu thập thừa thông tin cá nhân

POD và chứng từ thu tiền cần đủ cho xác minh, nhưng không nên mặc định chụp toàn bộ giấy tờ tùy thân, khuôn mặt, không gian nhà ở hoặc màn hình tài khoản ngân hàng. Dùng mã tham chiếu, xác nhận theo chính sách và hình ảnh đã giới hạn phạm vi cần thiết. Ví dụ học tập chỉ dùng dữ liệu giả; hồ sơ vận hành cần phân quyền theo vai trò và thời hạn lưu giữ được tổ chức xác định.

Chăm sóc khách hàng có thể cần xem bằng chứng người nhận đã thanh toán; không vì vậy mà được xem toàn bộ lịch sử thu nhập hoặc giao dịch khác trên tài khoản. Bản xuất gửi đối tác phải giới hạn đúng vận đơn, đúng khoản và đúng người được phép xem.

## 6. Sản phẩm mẫu: giao một phần và thu bằng hai phương thức

### 6.1. Dữ kiện và chính sách giả định

Đơn hàng `DH-620` được vận chuyển bằng vận đơn `VD-620`, gồm ba kiện. Mô hình của ví dụ cho phép một vận đơn chứa nhiều kiện. Chính sách đã xác nhận trước khi lên tuyến:

- Cho giao một phần theo từng kiện nguyên vẹn, không tách hàng bên trong kiện tại điểm nhận.
- COD và cước đã được phân bổ theo bảng dưới; không suy ra từ cân nặng hay số lượng sản phẩm.
- Người nhận chịu cước 20.000 đồng cho mỗi kiện thực nhận trong lần giao này; kiện chưa nhận chưa phát sinh cước người nhận ở lần này.
- Được kết hợp chuyển khoản vào tài khoản thu của doanh nghiệp và tiền mặt. Chuyển khoản phải có xác nhận của nguồn thanh toán được doanh nghiệp chấp nhận trước khi chốt.
- Không cho công nợ; không có khoản trả trước hay giảm giá. Không khấu trừ chi phí nào khỏi tiền mặt tài xế phải nộp.
- Việc trả COD cho người bán được theo dõi riêng với cước; ví dụ này không có bù trừ cước vào COD.

| Kiện | COD phân bổ | Cước nếu nhận | Kết quả người nhận chọn |
|---|---:|---:|---|
| `K-620-A` | 400.000 đồng | 20.000 đồng | Nhận |
| `K-620-B` | 350.000 đồng | 20.000 đồng | Nhận |
| `K-620-C` | 250.000 đồng | 20.000 đồng | Từ chối |
| Tổng nếu nhận đủ | 1.000.000 đồng | 60.000 đồng | Không phải phạm vi thực nhận |

### 6.2. Diễn biến lần giao `LG-620-01`

1. Tài xế quét ba kiện đến điểm giao, mở lần giao `LG-620-01`.
2. Người nhận chọn nhận A và B, từ chối C. Quy tắc giao một phần và phân bổ có hiệu lực được kiểm tra.
3. Hệ thống tính nghĩa vụ lần này: COD 750.000 đồng cộng cước 40.000 đồng, tổng **790.000 đồng**.
4. Nguồn thanh toán xác nhận giao dịch `TT-620-01` là 400.000 đồng cho nghĩa vụ này. Tài xế nhận thêm tiền mặt `TM-620-01` là 390.000 đồng, không có tiền thừa.
5. Theo quy tắc phân bổ đã thống nhất trong ví dụ, 400.000 đồng chuyển khoản vào COD; 350.000 đồng tiền mặt vào COD và 40.000 đồng tiền mặt vào cước.
6. POD xác nhận chỉ A và B đã bàn giao. C vẫn do tài xế giữ, được ghi nhận từ chối và chuyển về quy trình xử lý hàng chưa giao; không ghi như đã hoàn về kho khi chưa có bàn giao về kho.

Kết quả phải có thể giải thích cùng lúc:

```text
Đã giao: 2/3 kiện
COD đã thu cho phần giao: 750.000 đồng
Cước đã thu: 40.000 đồng
Tổng người nhận đã trả: 790.000 đồng
  - Tiền vào tài khoản thu doanh nghiệp: 400.000 đồng
  - Tiền mặt tài xế phải nộp: 390.000 đồng
COD của kiện chưa giao: 250.000 đồng, chưa thu
Cước 20.000 đồng của kiện C: chưa phát sinh trong lần giao này
```

Không yêu cầu người nhận trả 1.060.000 đồng rồi mới tự tính hoàn phần C, vì ví dụ đã quy định tính tiền theo phần thực nhận. Nếu một dịch vụ khác bắt buộc thu nguyên bộ hoặc không cho giao một phần, phải xây dựng quyết định khác, không áp dụng máy móc phép tính trên.

### 6.3. Đối soát và xác định trách nhiệm

Bảng kê cho lần giao này phải tách ít nhất COD, cước, kênh thu và người giữ tiền. Nếu tài xế chỉ nộp 380.000 đồng thay vì 390.000 đồng:

- Người nhận vẫn đã thanh toán đủ 790.000 đồng theo bằng chứng của lần giao.
- Tiền doanh nghiệp đã tiếp nhận là 400.000 đồng chuyển khoản cộng 380.000 đồng nộp tiền mặt, tổng 780.000 đồng.
- Có chênh lệch 10.000 đồng trên nghĩa vụ nộp tiền của tài xế, phải mở hồ sơ xác minh.
- Không tự động gọi người nhận đòi thêm 10.000 đồng, không giảm số COD đã ghi nhận khách trả và không coi khoản thiếu là giảm giá.
- Lịch chuyển COD cho người bán theo thỏa thuận và xử lý chênh lệch là vấn đề cần theo dõi riêng; tổng người nhận đã trả không phải bằng chứng tiền đã chuyển cho người bán.

Nếu cuối ngày tổng tiền nhiều vận đơn vẫn khớp nhưng một vận đơn thừa, một vận đơn thiếu cùng số tiền, vẫn phải sửa phân bổ. Đối soát theo tổng tuyến không đủ để phát hiện gắn nhầm khoản thu.

### 6.4. Bộ đầu ra hoàn chỉnh và lý do thiết kế

Bản ghi tổng hợp sau là sản phẩm đặc tả tối thiểu của ca này. Mọi dòng cùng tham chiếu `VD-620` và `LG-620-01`; các mã tham chiếu bên dưới là mã giả định dùng trong ca học tập.

| Hồ sơ đầu ra | Nội dung phải lưu và kết quả hiệu lực | Căn cứ nghiệm thu |
|---|---|---|
| Phạm vi lần giao | Nhận A, B; từ chối C; chỉ A, B ở trạng thái đã bàn giao | Nhật ký quét ba kiện và POD A, B phải đối chiếu được; C còn trong trách nhiệm tài xế cho tới bàn giao tiếp theo |
| Nghĩa vụ lần giao | COD 750.000 đồng, cước 40.000 đồng, tổng 790.000 đồng; giữ phiên bản phân bổ đã dùng | Không đưa COD 250.000 đồng của C hay cước chưa phát sinh của C vào số đã thu |
| Phân bổ tiền | `TT-620-01`: 400.000 đồng COD; `TM-620-01`: 350.000 đồng COD và 40.000 đồng cước | Tổng phân bổ 790.000 đồng, không vượt từng giao dịch; chuyển khoản có xác nhận hợp lệ, tiền mặt có biên nhận |
| Bảng kê thu hộ | COD tổng 750.000 đồng; cước tổng 40.000 đồng; doanh nghiệp nhận trực tiếp 400.000 đồng; tài xế phải nộp 390.000 đồng | Không yêu cầu tài xế nộp lại 400.000 đồng đã vào tài khoản doanh nghiệp |
| Kết quả đối soát ngoại lệ | Thực nhận tiền mặt 380.000 đồng; thiếu 10.000 đồng; hồ sơ chênh lệch do đối soát tiếp nhận, gắn tài xế và chứng từ nộp | Người nhận vẫn đã trả đủ; chỉ đóng chênh lệch khi có căn cứ xử lý được duyệt, không tự ghi đã nộp đủ |
| Nghĩa vụ với người bán | Theo dõi riêng COD đã thu 750.000 đồng và số đã chuyển trả theo chứng từ thực tế | Chưa có chứng từ chuyển trả trong ca này thì không ghi đã chuyển đủ cho người bán |

Ba điểm lựa chọn thiết kế cần được bảo vệ khi triển khai:

1. **Khóa phạm vi trước khi tính tiền:** A và B là cơ sở tính nghĩa vụ, không phải tổng đơn hay số kiện đã quét. Vì vậy kiện C bị từ chối không kéo theo một khoản thu rồi hoàn giả tạo.
2. **Tách giao dịch khỏi phân bổ:** một khoản tiền mặt 390.000 đồng được phân vào hai loại nghĩa vụ nhưng chỉ phát sinh một khoản tiền tài xế giữ. Điều này tránh cộng tiền hai lần khi tổng hợp COD và cước.
3. **Tách đã trả khỏi đã nộp:** POD, biên nhận và bảng kê chốt khách đã trả; chứng từ nộp xác nhận doanh nghiệp thực nhận. Nhánh thiếu 10.000 đồng vì vậy đi vào trách nhiệm nộp tiền, không mở lại khoản phải thu của khách.

Nếu gửi lại `TM-620-01` sau mất phản hồi, bộ đầu ra trên phải giữ nguyên số tiền và tham chiếu, chỉ bổ sung dấu vết tiếp nhận. Nếu sau đó nhận thêm một chuyển khoản thật có tham chiếu khác, phải ghi nhận khoản tiền đó và xử lý phần thừa, không dùng quy tắc chống gửi trùng để bỏ một khoản tiền thực nhận.

## 7. Xử lý các tình huống làm sai điều kiện thu và giao

### 7.1. Quét trùng và thông báo thanh toán trùng

Quét lại mã có thể do thiết bị phản hồi chậm, người dùng bấm lại hoặc hai lần đồng bộ. Tác động mong muốn là hiển thị lại kết quả đã có, không thêm lần bàn giao hoặc cộng thêm khoản thu.

Cần phân biệt:

- **Trùng sự kiện:** cùng mã sự kiện được gửi lại; chỉ áp dụng một lần.
- **Hai thao tác khác nhau lên cùng kiện:** có hai mã sự kiện nhưng cùng ý nghĩa chốt giao; phải kiểm tra quy tắc trạng thái, không chỉ kiểm tra mã sự kiện.
- **Hai giao dịch tiền thật sự khác nhau:** khác tham chiếu và đều được nguồn tin cậy xác nhận. Không được tự bỏ giao dịch thứ hai chỉ vì cùng số tiền; có thể là trả trùng và cần xử lý tiền thừa.

Một quét mã không được sinh tiền thu. Một thông báo thanh toán không được sinh bằng chứng người nhận đã nhận hàng. Đây là hai ranh giới đặc biệt quan trọng khi tự động cập nhật trạng thái.

### 7.2. Cập nhật sai thứ tự

Giả sử xác nhận thanh toán xảy ra trước POD, nhưng hệ thống nhận POD trước vì đường truyền chậm. Với dịch vụ thu trước hoặc trong bàn giao, máy chủ chưa đủ chứng cứ để chốt điều kiện tiền tại lúc nhận POD. Có thể đưa kết quả vào trạng thái chờ xác minh, rồi đánh giá lại khi chứng cứ đến, thay vì tự kết luận người nhận chưa trả hoặc xóa POD.

Nhật ký nên giữ riêng thời điểm nghiệp vụ xảy ra, thời điểm máy chủ nhận và nguồn xác nhận. Đồng hồ thiết bị có thể sai; không được dùng thời gian người dùng tự nhập làm căn cứ duy nhất chứng minh thu trước giao. Khi bằng chứng không chứng minh được thứ tự bắt buộc, phải giữ dấu vết ngoại lệ để người có trách nhiệm xác minh, không lùi thời gian giao dịch cho hợp lệ trên giấy.

Điều chỉnh khoản phải thu cũng có thể đến muộn. Quy tắc cần chỉ rõ phiên bản nghĩa vụ nào được tài xế dùng, ai duyệt thay đổi và việc thay đổi có áp dụng cho lần giao đang thực hiện hay không. Không ghi đè số cũ khiến không thể giải thích vì sao tài xế đã thu số tiền đó.

### 7.3. Mất kết nối tại điểm nhận

Không có mạng không làm mất trách nhiệm về tiền và hàng. Cần có chính sách riêng theo phương thức:

| Tình huống | Cách xử lý cần quy định trước |
|---|---|
| Thu tiền mặt khi thiết bị ngoại tuyến | Chỉ cho phép nếu dịch vụ chấp thuận, thiết bị có nghĩa vụ thu và quyền giao còn hiệu lực theo chính sách; ghi chứng từ cục bộ, mã sự kiện duy nhất và thông báo còn chờ đồng bộ |
| Khách chuyển khoản nhưng không lấy được xác nhận | Không coi ảnh chuyển khoản là đủ thay cho nguồn xác nhận. Chờ xác minh hoặc dùng phương thức thay thế được phép, có cơ chế ngăn thu trùng |
| Không kiểm tra được quyền trả sau hoặc hạn mức | Không tự cấp công nợ. Chỉ dùng ngoại lệ đã được cho phép với phạm vi và giới hạn rõ ràng; nếu không thì dừng bàn giao theo quy trình |
| Đã nhận tiền, đã giao nhưng đồng bộ không thành công | Giữ chứng cứ, không yêu cầu khách trả lại; hỗ trợ tra cứu và gửi lại cùng sự kiện thay vì tạo mới |

Cần mô tả thời hạn đồng bộ, nơi nhìn thấy các lần giao còn treo và người tiếp nhận khi hết thời hạn. Nếu một thiết bị báo “thành công” còn trung tâm báo “chưa xác nhận”, màn hình phải chỉ rõ thành công cục bộ hay đã được trung tâm tiếp nhận.

### 7.4. Khách đã trả nhưng yêu cầu thu vẫn còn

Đây là tình huống dễ dẫn tới thu hai lần. Tài xế cần một đường xử lý “đang xác minh đã trả” thay vì chỉ có hai lựa chọn thu tiếp hoặc ghi giao thất bại. Bộ phận hỗ trợ phải đối chiếu đúng người thụ hưởng, số tiền, tham chiếu và phạm vi thanh toán. Nếu cần thay phương thức, phải biết giao dịch cũ đang chờ, đã hủy hay có thể vẫn thành công sau đó.

Nếu sau khi thu tiền mặt lại có xác nhận chuyển khoản thành công cho cùng nghĩa vụ, hệ thống phải phát hiện số phân bổ vượt nghĩa vụ và tạo việc xử lý tiền thừa. Không tự coi chuyển khoản là cước phát sinh hoặc tự giữ cho lần giao sau.

### 7.5. Tiền thiếu, tiền thừa và tranh chấp

Phải tách các loại sai lệch trước khi chuyển xử lý:

| Sai lệch | Ví dụ | Hướng xác minh |
|---|---|---|
| Thu sai nghĩa vụ | Thu cả COD của kiện từ chối | So phạm vi POD với phiên bản phân bổ và biên nhận |
| Ghi sai kênh hoặc người giữ tiền | Khách chuyển khoản nhưng tài xế ghi tiền mặt | Đối chiếu tham chiếu nguồn thanh toán, sửa bằng điều chỉnh có dấu vết |
| Nộp thiếu tiền đã thu | Phải nộp 390.000 đồng nhưng chỉ nhận 380.000 đồng | So khoản thu, chứng từ nộp, kiểm đếm và bàn giao trách nhiệm |
| Tiền vào chưa gắn được vận đơn | Có xác nhận tiền nhưng thiếu nội dung nhận diện | Giữ khoản chờ phân bổ, không tự chọn một vận đơn có số tiền gần giống |
| Người nhận phủ nhận đã nhận hàng hoặc đã trả tiền | POD và lời khai không thống nhất | Khóa kết luận tự động đang tranh chấp, giữ chứng cứ và giao đầu mối xử lý |

Không xóa khoản gốc rồi nhập lại cho tổng số khớp. Điều chỉnh phải tham chiếu bản ghi gốc, lý do, người đề nghị, người duyệt nếu cần và tác động đến số còn phải nộp hoặc hoàn.

### 7.6. Đã thu tiền nhưng không bàn giao được, hoặc hoàn hàng sau giao

Nếu đã thu trước mà lần giao thất bại, khoản tiền vẫn cần được theo dõi. Có thể giữ cho lần giao tiếp theo hoặc đưa vào luồng hoàn theo điều khoản được áp dụng, nhưng không tự quyết chỉ từ việc tài xế bấm “không giao được”. Người nhận phải được tránh bị thu lại trong lần giao mới.

Nếu đã giao rồi phát sinh yêu cầu hoàn hàng, cần tách:

1. Yêu cầu hoàn có được chấp thuận không, và hàng nào được nhận lại?
2. Ai đang giữ hàng hoàn, đã có xác nhận tiếp nhận tại kho hay chưa?
3. Khoản nào được hoàn: tiền hàng, cước, hay phần cụ thể theo quyết định?
4. Ai có quyền hoàn, tiền hoàn từ đâu, trả cho ai và theo phương thức nào?
5. Hoàn tiền đã thực hiện và được xác nhận hay mới chỉ được duyệt?

Tài xế nhận lại một kiện không mặc nhiên có quyền lấy tiền của các vận đơn khác để trả khách. Mọi bù trừ được phép phải có quy tắc và chứng từ; không dùng số dư tiền mặt trên tuyến như một quỹ hoàn tự do.

## 8. Yêu cầu nghiệp vụ và tiêu chí nghiệm thu có thể kiểm chứng

Các tiêu chí dưới đây áp dụng cho các chính sách minh họa đã nêu. Khi đưa vào dự án, cần thay bằng quy tắc dịch vụ được phê duyệt và dữ liệu mô hình thực tế.

### Nhóm A: quyền giao và phạm vi thu

**A1. Đã trả tiền hàng nhưng còn cước**

- Cho vận đơn có COD đã thanh toán đủ, còn cước người nhận chịu 25.000 đồng.
- Khi tài xế mở yêu cầu thu, chỉ hiện số phải thu 25.000 đồng, đồng thời thấy tách biệt COD đã trả và cước chưa trả.
- Không tạo khoản thu COD mới từ thao tác quét kiện.

**A2. Giao một phần có phân bổ hợp lệ**

- Với `VD-620`, khi A và B được chọn nhận còn C từ chối, số phải thu là 790.000 đồng.
- Khi đủ 400.000 đồng chuyển khoản đã xác nhận và 390.000 đồng tiền mặt, chỉ A và B được chốt bàn giao.
- C còn được theo dõi trong trách nhiệm giữ hàng của tài xế; số COD 250.000 đồng của C chưa thu.

**A3. Không có quyền giao một phần**

- Cho dịch vụ bắt buộc giao nguyên bộ, người nhận muốn nhận một trong hai kiện.
- Hệ thống không tự chia đôi tiền và không cho chốt giao một phần như một kết quả bình thường.
- Nếu phát sinh đề nghị ngoại lệ, phải chuyển đúng người có thẩm quyền; yêu cầu chưa được duyệt không làm thay đổi quyền giao.

**A4. Trả sau được phép và trả sau không được phép**

- Với tài khoản còn hiệu lực, đủ hạn mức và đúng chủ thể trả, chốt POD tạo nghĩa vụ công nợ có hạn trả; số tiền mặt tài xế thu bằng 0 nếu không có khoản thu riêng.
- Với tài khoản bị khóa hoặc không có điều khoản trả sau, lời hứa trả ngày mai không cho phép chốt theo cơ chế công nợ.

### Nhóm B: tính duy nhất và đồng bộ

**B1. Gửi lại cùng chứng từ thu**

- Khi thiết bị gửi lại cùng sự kiện tiền mặt vì chưa nhận phản hồi, chỉ có một khoản thu hiệu lực.
- Bảng kê không tăng gấp đôi, nhưng lịch sử tiếp nhận có thể thể hiện các lần gửi lại.

**B2. Hai chuyển khoản thật cho một nghĩa vụ**

- Khi có hai tham chiếu thanh toán khác nhau đều hợp lệ, không bỏ một khoản chỉ vì trùng số tiền.
- Phần vượt nghĩa vụ được đưa vào xử lý tiền thừa; không tăng số COD được phép thu.

**B3. POD đến trước xác nhận thanh toán**

- Với dịch vụ yêu cầu thanh toán trước giao, POD đến trước chưa đủ để kết luận đã hoàn tất điều kiện tiền.
- Khi xác nhận đến sau và liên kết đúng nghĩa vụ, kết quả được đánh giá lại có dấu vết.
- Nếu không chứng minh được điều kiện thu trước đã được đáp ứng, hồ sơ ngoại lệ không bị xóa bởi thao tác đồng bộ lại.

**B4. Hoạt động ngoại tuyến đã được cho phép**

- Bản ghi tiền mặt và POD lưu cục bộ với mã sự kiện riêng cho từng loại; mỗi mã được giữ nguyên khi gửi lại.
- Người vận hành thấy rõ trạng thái chờ đồng bộ; trường hợp quá thời hạn được đưa vào danh sách xử lý.
- Không áp dụng quyền ngoại tuyến của tiền mặt cho chuyển khoản chưa được xác minh.

### Nhóm C: đối soát và hoàn tiền

**C1. Tài xế nộp thiếu**

- Với `LG-620-01`, tiền mặt phải nộp là 390.000 đồng; xác nhận thực nhận 380.000 đồng tạo chênh lệch 10.000 đồng.
- Trạng thái người nhận đã trả đủ không bị đổi thành còn thiếu 10.000 đồng.
- Hồ sơ lệch tiền chỉ ra tài xế, bảng kê, chứng từ thu và chứng từ nộp liên quan.

**C2. Tổng khớp nhưng phân bổ sai**

- Cho hai vận đơn có khoản thu bị gắn đổi chỗ và tổng tuyến không đổi.
- Đối soát cấp vận đơn vẫn phát hiện sai lệch; không đóng đối soát chỉ vì tổng tuyến khớp.

**C3. Hoàn tiền đã duyệt nhưng chưa thực hiện**

- Khi yêu cầu hoàn được duyệt, hiển thị khoản phải hoàn và đầu mối thực hiện.
- Chỉ có xác nhận hoàn tiền hợp lệ mới chuyển sang đã hoàn tiền; một quét nhận hàng hoàn không đủ để chuyển trạng thái đó.

## 9. Hồ sơ BA cần bàn giao cho đội vận hành và phát triển

Không cần mô tả toàn bộ hệ thống thanh toán để làm rõ nghiệp vụ giao nhận. Tuy nhiên, bộ đặc tả nên đủ các thành phần sau:

1. **Ma trận dịch vụ:** thu trước, tại điểm giao hay trả sau; bên trả cước; phương thức cho phép; quyền kiểm hàng; quyền giao một phần; điều kiện ngoại tuyến.
2. **Định nghĩa phạm vi nghĩa vụ:** quan hệ đơn hàng, vận đơn, kiện và lần giao; nguồn phân bổ COD, phí; phiên bản và hiệu lực của điều chỉnh.
3. **Bảng chuyển trạng thái:** điều kiện nào cho phép chốt giao; sự kiện nào chỉ ghi tiền; trạng thái chờ nào cần người xử lý và thời hạn xử lý theo thỏa thuận vận hành.
4. **Danh mục bằng chứng:** quét mã, POD, giao dịch thanh toán, bảng kê và chứng từ nộp; nguồn nào là căn cứ cho từng quyết định, ai được xem.
5. **Quy trình ngoại lệ:** đã trả nhưng chưa cập nhật, thu trùng, không có mạng, thu thiếu, nộp thiếu, giao dở dang, hoàn hàng và hoàn tiền.
6. **Tiêu chí nghiệm thu:** có ví dụ số tiền, phạm vi kiện, người giữ hàng, người giữ tiền và kết quả mong đợi; không chỉ kiểm tra thông báo trên màn hình.

Chỉ số theo dõi nên gắn đúng vấn đề: tỷ lệ lần giao bị treo vì xác minh tiền; thời gian xử lý khoản tiền chưa phân bổ; số vụ thu trùng; tỷ lệ lệch tiền mặt; số lần giao trả sau thiếu căn cứ; thời gian từ duyệt hoàn đến xác nhận hoàn. Mỗi chỉ số phải nêu tử số, mẫu số hoặc mốc bắt đầu/kết thúc; không dùng một tỷ lệ “giao thành công” để đại diện cho tất cả chất lượng thu và quyết toán.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| 1. Thấy đơn hàng “đã thanh toán” thì cho giao ngay | Gộp tiền hàng với cước, bỏ sót khoản cước người nhận chịu | Sai: COD đã trả nên số thu bằng 0. Đúng: hiển thị COD đã trả và cước còn phải thu riêng, kiểm tra đủ cả nghĩa vụ bắt buộc trước bàn giao |
| 2. Chia đều COD khi khách chỉ nhận một kiện | Không có nguồn phân bổ được duyệt; có thể thu sai giá trị hàng và làm lệch hoàn tiền | Chỉ mở giao một phần khi dịch vụ cho phép và có bảng phân bổ hiệu lực; nếu thiếu thì chờ điều phối, không tự lấy tổng chia số kiện |
| 3. Dùng ảnh chuyển khoản làm xác nhận tiền đã đến | Ảnh không chứng minh đúng người thụ hưởng, hiệu lực hay phân bổ cho lần giao | Đưa vào chờ xác minh; chỉ phân bổ khoản thanh toán khi nguồn được chấp nhận xác nhận đúng tham chiếu và phạm vi |
| 4. Quét lại hoặc gửi lại làm tăng khoản thu | Đồng nhất số lần nhận thông báo với số giao dịch thật, khiến khách hoặc tài xế bị đòi tiền hai lần | Gửi lại cùng mã sự kiện chỉ áp dụng một lần; thêm kiểm tra chốt cùng kiện trong cùng lần giao, nhưng không bỏ hai giao dịch thật chỉ vì cùng số tiền |
| 5. Ghi tiền mặt giả để chốt đơn trả sau | Dùng trạng thái đã thu thay cho công nợ, khiến bảng kê buộc tài xế nộp tiền không có thật | Ghi POD và công nợ với chủ thể, điều khoản, hạn trả; số tiền mặt bằng 0 nếu không có khoản thu riêng |
| 6. Nộp thiếu thì mở lại khoản khách còn nợ | Trộn trách nhiệm khách trả với tài xế nộp; thu lại từ người đã trả đủ | Giữ khách đã thanh toán; tính chênh lệch giữa tiền mặt phải nộp và thực nhận, chuyển hồ sơ có bảng kê và chứng từ cho đối soát |
| 7. POD đến trước thì tự sửa giờ thu tiền về trước | Nhầm thứ tự hệ thống nhận với thứ tự nghiệp vụ, làm mất bằng chứng ngoại lệ | Giữ thời điểm xảy ra và thời điểm nhận riêng; chờ nguồn tiền để đánh giá lại, giữ ngoại lệ nếu không chứng minh được thứ tự bắt buộc |
| 8. Mất mạng thì coi mọi phương thức đều được giao ngoại tuyến | Quyền thu tiền mặt cục bộ bị áp dụng sang chuyển khoản chưa xác minh hoặc trả sau không kiểm tra được hạn mức | Đặc tả quyền ngoại tuyến theo từng dịch vụ và phương thức; giữ sự kiện/POD chờ đồng bộ, không tự cấp công nợ hay tin ảnh chuyển tiền |

## Bài thực hành

Mỗi bài dưới đây là một tình huống giả định độc lập, không cộng dồn số tiền hoặc kết quả giữa các bài. Trình tự đi từ xác định nghĩa vụ, xử lý sự kiện lặp đến đối soát và thiết kế trạng thái ngoại lệ.

1. **Trả trước và phần cước còn lại.** Một vận đơn có tiền hàng 600.000 đồng đã được nguồn có thẩm quyền xác nhận thanh toán. Cước người nhận chịu là 30.000 đồng, chưa trả. Dịch vụ thu đủ trước khi trao hàng, không cho công nợ. Người nhận đưa ảnh một chuyển khoản 600.000 đồng và yêu cầu giao ngay. Hãy lập kết quả gồm COD còn thu, cước còn thu, tổng còn thu và quyết định được/chưa được bàn giao; giải thích ảnh đó có giải quyết phần cước không.

2. **Thu trùng do mất phản hồi.** Tài xế nhận đúng 210.000 đồng tiền mặt, lưu sự kiện `TM-X1`, nhưng không thấy phản hồi nên thiết bị gửi lại `TM-X1` hai lần. Người nhận chỉ nhận hàng một lần. Hãy xác định số tiền trên bảng kê, số sự kiện tiền hiệu lực, số lượt gửi trong nhật ký và viết một tiêu chí nghiệm thu chống cộng trùng.

3. **Giao trả sau.** Một tài khoản doanh nghiệp được phép giao trước, trả sau 7 ngày tính từ ngày có POD hợp lệ. Lần giao có nghĩa vụ 900.000 đồng; tài khoản còn đủ hạn mức và được xác minh đúng chủ thể. Khi đã có POD hợp lệ, có được ghi “đã thu tiền mặt 900.000 đồng” để chốt giao không? Hãy lập một dòng kết quả gồm hàng, tiền mặt, công nợ, quy tắc hạn trả, đầu mối theo dõi và cách xử lý khi hồ sơ công nợ chưa được hệ thống trung tâm tiếp nhận.

4. **Nộp thiếu sau khi thu đủ.** Bảng kê có COD tiền mặt 1.250.000 đồng, không có cước, hoàn tiền, bù trừ hay khoản được phép giữ lại. Tài xế nộp 1.200.000 đồng có xác nhận. Khách đã có biên nhận trả đủ. Hãy tính chênh lệch, chỉ ra quan hệ trách nhiệm phát sinh và liệt kê ít nhất ba chứng cứ phải nối trong hồ sơ; nêu trạng thái thanh toán của khách sau đối soát.

5. **Tiền và hàng không cùng trạng thái.** Khách đã trả trước 450.000 đồng vào tài khoản thu của doanh nghiệp và được xác nhận; tiền thuộc nghĩa vụ vận đơn này, chưa chuyển trả người bán. Lần giao thất bại vì không gặp người nhận; không có POD bàn giao và tiền chưa được hoàn. Tài xế vẫn giữ nguyên kiện; chưa có quyết định giao lại hay hoàn tiền. Có thể ghi “chưa thu tiền” hoặc “đã hoàn tiền” chỉ để đóng lần giao không? Hãy thiết kế kết quả trên ba trục hàng, nghĩa vụ thanh toán và quyết toán tiền; chỉ định các việc còn mở cho điều phối, chăm sóc khách hàng và đối soát, rồi viết hai tiêu chí nghiệm thu ngăn kết luận sai.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **COD còn thu 0 đồng; cước còn thu 30.000 đồng; tổng 30.000 đồng; chưa được bàn giao.** Khoản tiền hàng đã xác nhận không bị thu lại; ảnh chuyển 600.000 đồng không chứng minh phần cước đã thanh toán. Chỉ bàn giao khi khoản cước bắt buộc được xác nhận đủ theo dịch vụ hoặc có ngoại lệ hợp lệ đúng thẩm quyền, không phải vì khách đưa ảnh.

2. **Bảng kê 210.000 đồng, một sự kiện thu hiệu lực, ba lượt gửi.** Cùng `TM-X1` được tiếp nhận lại không tạo khoản tiền mới, nên không thể thành 630.000 đồng. Tiêu chí: Cho khoản `TM-X1` đã ghi hiệu lực 210.000 đồng; khi nhận lại cùng sự kiện hai lần, thì tổng tiền và số khoản thu hiệu lực không đổi, nhật ký tiếp nhận vẫn truy được ba lượt gửi gắn đúng lần giao và nghĩa vụ.

3. **Hàng đã giao theo POD; tiền mặt 0 đồng; công nợ 900.000 đồng; hạn trả theo mốc POD cộng 7 ngày đã thỏa thuận; bộ phận công nợ tiếp nhận.** Không ghi thu tiền mặt giả vì doanh nghiệp chưa nhận khoản tiền đó từ người nhận. Hồ sơ nợ phải có chủ thể trả, điều khoản cho phép và liên kết POD; nếu chưa tiếp nhận được thì có bản ghi chờ tiếp nhận, đầu mối và hạn xử lý theo vận hành, không xóa nợ hay gửi tạo trùng.

4. **Chênh lệch thiếu 50.000 đồng ở khâu tài xế nộp tiền cho doanh nghiệp.** Đối chiếu ít nhất biên nhận COD 1.250.000 đồng, bảng kê nghĩa vụ nộp của tài xế và xác nhận nộp 1.200.000 đồng, cùng tham chiếu vận đơn/lần giao. Khách vẫn đã trả đủ vì biên nhận thu hợp lệ không bị phủ định bởi việc tài xế nộp thiếu; chuyển đối soát xác minh chứ không phát sinh khoản đòi khách trả lại.

5. **Ba trục phải phản ánh ba sự thật riêng:** hàng chưa giao, tài xế còn giữ kiện; khách đã thanh toán 450.000 đồng và chưa được hoàn; tiền đã vào doanh nghiệp, chưa chuyển trả người bán và chưa có khoản hoàn thực hiện. Điều phối nhận việc quyết định tuyến giao lại hoặc luồng xử lý hàng; chăm sóc khách hàng xác nhận phương án theo dịch vụ, không tự hứa hoàn; đối soát giữ liên kết khoản đã trả với nghĩa vụ, theo dõi quyết định giữ tiền hay khoản phải hoàn khi được duyệt. Không được ghi “chưa thu” hay “đã hoàn” vì cả hai đều trái chứng cứ. Hai tiêu chí nghiệm thu:
   - Cho khoản trả trước 450.000 đồng đã xác nhận, khi lần giao thất bại không có POD, thì hàng vẫn chưa giao nhưng trạng thái đã thanh toán và tham chiếu tiền không bị xóa; lần giao mới không yêu cầu thu lại cùng nghĩa vụ.
   - Cho chưa có quyết định và xác nhận hoàn tiền, khi đóng kết quả lần giao thất bại, thì không sinh trạng thái đã hoàn; hồ sơ tiền vẫn có đầu mối xử lý, chỉ cập nhật hoàn sau bằng chứng hợp lệ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “tài xế đã thu COD” và “doanh nghiệp đã chuyển COD cho người bán” không thể dùng chung một trạng thái?
2. Đơn hàng, vận đơn và kiện hàng khác nhau thế nào khi xác định phạm vi được thu tiền ở một lần giao?
3. Hai giao dịch ngân hàng có hai tham chiếu khác nhau nhưng cùng số tiền có chắc là thông báo trùng không? Điều gì cần xảy ra nếu tổng tiền vượt nghĩa vụ?
4. Vì sao tổng tiền tuyến khớp vẫn chưa đủ để đóng đối soát từng vận đơn?
5. Quyền thu tiền mặt ngoại tuyến có tự cho phép tài xế chấp nhận chuyển khoản bằng ảnh hoặc tự cấp công nợ không?
6. Khi POD và xác nhận tiền đến máy chủ sai thứ tự, cần giữ những mốc thời gian nào và tại sao không được tự lùi giờ thu tiền?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Đây là hai lần bàn giao trách nhiệm tiền khác nhau.** Đã thu chứng minh khoản khách trả và bên đang giữ tiền; chuyển COD cho người bán cần chứng từ chuyển trả riêng. Tiền có thể còn do tài xế giữ hoặc doanh nghiệp đang chờ chuyển nên không thể suy từ sự kiện đầu ra sự kiện sau.
2. **Đơn hàng là cam kết mua bán, vận đơn là hồ sơ dịch vụ, kiện là đơn vị hàng vật lý; lần giao là lượt thực hiện có kết quả riêng.** Số tiền được thu phải theo nghĩa vụ và phân bổ được duyệt cho các kiện thực nhận trong lượt đó, không mặc nhiên bằng tổng đơn hay chia đều theo số kiện.
3. **Không chắc; đó có thể là hai khoản tiền thật.** Phải kiểm tra nguồn xác nhận và tham chiếu, ghi nhận sự thật tiền nhận; phần vượt không được phân bổ quá nghĩa vụ mà phải đưa vào luồng xử lý tiền thừa. Chỉ gửi lại cùng thông báo không tạo thêm giao dịch.
4. **Sai phân bổ có thể bù trừ ở cấp tổng.** Một vận đơn thừa 20.000 đồng và vận đơn khác thiếu 20.000 đồng vẫn có tổng đúng, nhưng sai người được ghi nhận thanh toán hoặc sai khoản COD cần chuyển trả. Cần đối chiếu đến từng nghĩa vụ và chứng từ.
5. **Không.** Quyền ngoại tuyến được xét theo dịch vụ, phương thức và hiệu lực dữ liệu; tiền mặt được phép ghi cục bộ không cung cấp xác nhận tiền ngân hàng hay quyền trả sau. Nếu thiếu điều kiện tương ứng thì dừng bàn giao hoặc chuyển xác minh theo chính sách.
6. **Giữ thời điểm nghiệp vụ xảy ra và thời điểm máy chủ nhận, kèm nguồn xác nhận và độ tin cậy của đồng hồ thiết bị.** Thứ tự nhận thông báo không chứng minh thứ tự thực tế; lùi giờ sẽ xóa dấu vết vi phạm nếu có. Chờ chứng cứ rồi đánh giá lại, giữ ngoại lệ khi không chứng minh được điều kiện thu trước giao.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lần giao xác định được vận đơn, các kiện thuộc phạm vi và người đang giữ từng kiện chưa giao.
- [ ] Quy tắc dịch vụ chỉ rõ thu trước, tại điểm nhận hoặc trả sau; có căn cứ và người duyệt quyền trả sau/ngoại lệ.
- [ ] COD, cước, điều chỉnh và khoản đã trả được tách; số còn phải thu khớp đúng phiên bản nghĩa vụ đang có hiệu lực.
- [ ] Giao một phần chỉ dùng phân bổ được duyệt; POD không chứa kiện từ chối và không tự đánh dấu kiện đó đã hoàn kho.
- [ ] Bản ghi thanh toán có nguồn xác nhận, tham chiếu và tổng phân bổ không vượt giao dịch; ảnh chuyển khoản chưa xác minh không đủ để mở quyền giao.
- [ ] Gửi lại cùng sự kiện quét/thu không tăng số kiện đã giao hay số tiền; hai giao dịch thật vẫn được nhận diện và xử lý phần thừa.
- [ ] Kiểm thử POD đến trước xác nhận tiền giữ cả hai mốc thời gian và không sửa lùi lịch sử để vượt cổng điều kiện.
- [ ] Chính sách mất kết nối chỉ rõ phương thức được phép, quyền còn hiệu lực, nơi lưu chứng cứ, hạn đồng bộ và người tiếp nhận quá hạn.
- [ ] Bảng kê tách COD, cước, kênh thu, người giữ tiền; không yêu cầu tài xế nộp lại tiền đã vào tài khoản doanh nghiệp.
- [ ] Kiểm thử nộp thiếu mở chênh lệch của người nộp; không thay trạng thái khách đã trả đủ; kiểm tra cả phân bổ cấp vận đơn dù tổng tuyến khớp.
- [ ] Hoàn hàng, duyệt hoàn tiền và thực hiện hoàn tiền có chứng cứ riêng; không tự lấy tiền tuyến khác để hoàn hoặc ghi đã hoàn khi mới được duyệt.
- [ ] POD và bản xuất chứng từ chỉ chứa dữ liệu cần thiết; quyền xem đúng vai trò và mọi điều chỉnh còn tham chiếu bản ghi gốc.

## Kết luận

Phân tích thu tiền trong giao hàng là xác định **đúng nghĩa vụ, đúng phạm vi kiện, đúng thời điểm được bàn giao và đúng bên đang chịu trách nhiệm về tiền**. Nhật ký quét mã cho biết hàng đã được thao tác; POD cho biết phần hàng đã bàn giao; chứng từ thanh toán và bảng kê cho biết tiền đã được thu, phân bổ và nộp ở đâu. Chỉ khi nối được các bằng chứng này mà vẫn giữ riêng các trạng thái hàng, thanh toán và quyết toán, quy tắc dịch vụ mới có thể vận hành và nghiệm thu được cả trong những ca giao một phần, quét trùng, sai thứ tự, mất mạng hoặc lệch COD.

## Tài liệu tham khảo

Các nguồn sau dùng để tra cứu chính sách và chuẩn bằng chứng. Với cổng dịch vụ có đường dẫn thay đổi, liên kết dẫn trang chủ chính thức và nêu từ khóa cần tìm; khi áp dụng phải lấy điều khoản của đúng dịch vụ, thị trường và hợp đồng, không suy ra chính sách chung từ ca giả định trong bài.

1. [Vietnam Post — Cổng thông tin dịch vụ](https://vietnampost.vn/)
   - Tra cứu “Phát hàng thu tiền COD”, phạm vi thu hộ và điều kiện giao, chuyển trả tiền của dịch vụ được lựa chọn; dùng để đặt câu hỏi xác nhận nghĩa vụ và trách nhiệm trong đặc tả.
2. [Viettel Post — Cổng dịch vụ chuyển phát](https://viettelpost.com.vn/)
   - Tra cứu dịch vụ thu hộ, hướng dẫn thanh toán và đối soát COD; đối chiếu quy định tiền hàng, phí và bằng chứng mà đơn vị vận hành chấp nhận.
3. [UPS — Cổng thông tin dịch vụ và thanh toán](https://www.ups.com/)
   - Chọn đúng quốc gia rồi tra cứu “Billing and Payment” và điều khoản tài khoản; dùng để phân biệt thanh toán khoản đến hạn theo tài khoản với việc tài xế thu tiền mặt tại điểm nhận, không mặc định mọi khách được trả sau.
4. [GS1 — EPCIS](https://www.gs1.org/standards/epcis)
   - Tra cứu cách mô tả sự kiện truy xuất về đối tượng hàng, thời gian, địa điểm và ngữ cảnh; hỗ trợ liên kết quét mã với lần giao. EPCIS không tự xác nhận tiền đã thu hay cấp quyền giao trả sau.
