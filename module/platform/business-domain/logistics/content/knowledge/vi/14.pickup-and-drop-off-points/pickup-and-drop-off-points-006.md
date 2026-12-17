# Xác thực người nhận hoặc người được ủy quyền khi đến lấy

> **Trọng tâm bài học:** Phân tích quyết định xuất từng kiện tại điểm nhận bằng cách nối đúng người đến lấy, quyền nhận còn hiệu lực, nghĩa vụ COD và bằng chứng bàn giao. **Nguyên tắc cốt lõi:** Xác thực đạt chỉ là một điều kiện, không thay thế quyền nhận và không chứng minh hàng đã được giao; mỗi kiện chỉ được bàn giao thành công một lần trong phạm vi quyền được chấp thuận.

## Mục tiêu học tập

- Phân biệt việc tìm thấy hàng, xác thực người đến lấy, kiểm tra quyền nhận và bàn giao thực tế.
- Mô tả điều kiện nhận thay theo danh sách kiện, điểm nhận, thời hạn và số lần sử dụng.
- Xác định trạng thái từng kiện và quyền còn lại khi lấy một phần, quét trùng hoặc nhận sự kiện sai thứ tự.
- Đối chiếu nhật ký quét, POD và bảng kê COD để phân loại sai lệch bàn giao với sai lệch nộp quỹ.
- Viết tiêu chí nghiệm thu cho quyết định xuất hàng, tình huống mất kết nối và việc bảo vệ dữ liệu của người nhận.

## 1. Bài toán tại điểm gửi và nhận

Một kiện hàng đã đến điểm nhận không có nghĩa bất kỳ người nào đọc đúng mã vận đơn cũng được lấy. Nhân viên phải trả lời được bốn câu hỏi trước khi chuyển quyền giữ hàng:

1. Đúng kiện, đúng điểm và kiện đang được phép xuất trả hay chưa?
2. Người đứng tại quầy được nhận với tư cách nào: người nhận đã đăng ký hay người được ủy quyền?
3. Quyền nhận còn hiệu lực, áp dụng cho những kiện nào và đã được sử dụng đến đâu?
4. Các điều kiện kèm theo như thu hộ, kiểm tra ngoại quan và bằng chứng bàn giao đã đầy đủ chưa?

Mục tiêu không phải thu thập càng nhiều thông tin cá nhân càng tốt. Mục tiêu là có đủ căn cứ nghiệp vụ để giao **đúng người, đúng kiện, đúng số tiền và đúng một lần**, đồng thời giải thích được một quyết định giao hoặc từ chối giao khi có khiếu nại.

Trong bài này, “điểm nhận” là điểm có trách nhiệm bảo quản và xuất trả kiện cho người đến lấy. Đó có thể là bưu cục, cửa hàng đối tác hoặc quầy nhận hàng. Ví dụ và ngưỡng xử lý đều là giả định học tập, không phải yêu cầu pháp luật hoặc chính sách bắt buộc của mọi doanh nghiệp. Với hàng hạn chế người nhận hoặc dịch vụ đặc thù, BA phải dùng điều kiện đã được đơn vị vận chuyển phê duyệt; không tự mở cơ chế nhận thay.

## 2. Những đối tượng không được gộp làm một

| Đối tượng | Ý nghĩa trong quy trình | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng | Yêu cầu mua bán hoặc yêu cầu thực hiện của khách | Đánh dấu cả đơn đã nhận chỉ vì một kiện đã ra khỏi quầy |
| Vận đơn | Hồ sơ vận chuyển theo mô hình của nhà vận chuyển, gắn dịch vụ và các kiện thuộc phạm vi vận chuyển | Cho rằng biết mã vận đơn là có quyền nhận toàn bộ hàng |
| Kiện hàng | Đơn vị vật lý có mã nhận dạng riêng, đang do một bên giữ | Giao kiện cùng người nhận nhưng ngoài phạm vi được ủy quyền |
| Lần giao | Một lần thực hiện giao theo mô hình vận hành, có kết quả và bằng chứng riêng | Coi mỗi lần quét hoặc mỗi lần khách hỏi tại quầy là một lần giao thành công |
| Lượt đến lấy | Một lần người đến quầy đề nghị nhận hàng | Đồng nhất “đã đến lấy” với “đã bàn giao” |
| Hồ sơ ủy quyền | Căn cứ cho phép một người khác nhận một phạm vi hàng cụ thể | Coi một lần được nhận thay là quyền thường xuyên cho các đơn tiếp theo |
| Phiên xác thực | Lần kiểm tra người đến lấy bằng phương thức được chấp nhận | Dùng kết quả xác thực cũ không giới hạn cho những lượt khác |
| Bằng chứng bàn giao | Hồ sơ ghi nhận kiện thực tế đã được chuyển cho ai, lúc nào, tại đâu và theo căn cứ nào | Dùng chữ ký không gắn danh sách kiện làm chứng cứ đã giao cả vận đơn |
| Giao dịch COD | Khoản thu hộ phải thu, đã thu và phải nộp tương ứng với nghĩa vụ được xác định | Coi “đã thu COD” là đồng nghĩa “đã giao hàng”, hoặc coi hàng đã giao là tiền đã nộp đủ |

Quan hệ giữa đơn hàng, vận đơn và kiện có thể khác nhau theo doanh nghiệp. Trong ví dụ của bài, một đơn có một vận đơn và vận đơn gồm ba kiện. Đây là giả định để phân tích, không phải quy tắc chung của logistics.

Một lượt đến quầy có thể kết thúc mà không có kiện nào được giao. Nếu hệ thống xem nhận tại điểm là một loại lần giao, cần chỉ rõ mã lần giao, các kiện liên quan và kết quả từng kiện. Không tự tạo thêm một lần giao thành công khi nhân viên quét lại mã để tra cứu.

### Xác thực khác với kiểm tra quyền nhận

- **Xác thực:** người đang làm thủ tục đáp ứng cách nhận diện được chính sách chấp nhận cho vai trò của họ.
- **Kiểm tra quyền nhận:** người đó có quyền lấy đúng những kiện này, tại điểm này, vào thời điểm này hay không.
- **Xác nhận bàn giao:** các kiện cụ thể đã thực sự chuyển từ bên giữ hàng sang người nhận được chấp thuận.

Một người có thể được xác thực đúng nhưng giấy ủy quyền đã hết hạn. Ngược lại, có hồ sơ ủy quyền còn hạn nhưng người đứng tại quầy không khớp người được chỉ định. Cả hai trường hợp đều chưa đủ điều kiện xuất hàng.

## 3. Chính sách xác thực phải xuất phát từ nghĩa vụ giao nhận

BA cần làm rõ chính sách với bộ phận vận hành, chăm sóc khách hàng, quản lý rủi ro và bên đặt dịch vụ. Không bắt đầu bằng câu hỏi “dùng OTP hay giấy tờ?” mà bắt đầu bằng “được giao cho ai, theo căn cứ nào?”.

### 3.1 Các quyết định nghiệp vụ phải có câu trả lời

| Câu hỏi | Nội dung cần chốt |
|---|---|
| Ai có quyền tạo ủy quyền? | Người nhận hợp lệ, người gửi hay chủ thể khác theo hợp đồng; cách xác minh đúng chủ thể đó |
| Dịch vụ nào được nhận thay? | Hàng thông thường, hàng có điều kiện, hàng cấm chuyển quyền nhận theo dịch vụ |
| Người nhận trực tiếp được xác thực thế nào? | Phương thức được phê duyệt và các thuộc tính cần đối chiếu, không chỉ một màn hình tra cứu |
| Người nhận thay cần gì? | Hồ sơ ủy quyền hợp lệ và cách xác thực người được ủy quyền |
| Phạm vi nhận thay là gì? | Kiện cụ thể hoặc toàn bộ tập kiện đã xác định; có bao gồm COD hay không |
| Có được lấy một phần không? | Theo từng kiện hay chỉ toàn bộ vận đơn; trường hợp không thể chia nghĩa vụ COD |
| Quyền được dùng thế nào? | Một lượt duy nhất hay mỗi kiện một lần trong thời hạn; cách xử lý phần chưa dùng |
| Khi nào hết hiệu lực? | Hết hạn, bị thu hồi, đổi người nhận, hủy vận chuyển, hoàn tất toàn bộ phạm vi |
| Ai xử lý ngoại lệ? | Vai trò có thể yêu cầu rà soát, sửa dữ liệu có căn cứ hoặc phát hành lại quyền theo quy trình |
| Lưu bằng chứng gì? | Kết quả kiểm tra, căn cứ quyền nhận, danh sách kiện, số tiền và dấu vết người thực hiện |

Không có một tổ hợp bằng chứng phù hợp cho mọi loại hàng. Nếu doanh nghiệp chọn mã nhận hàng làm phương thức nhận trực tiếp cho một dịch vụ, BA phải ghi rõ phạm vi được áp dụng và điều kiện kèm theo. Không suy rộng rằng bất kỳ mã hoặc ảnh chụp màn hình nào cũng thay thế việc kiểm tra quyền nhận.

### 3.2 Vai trò của các loại bằng chứng

| Bằng chứng/phương thức | Có thể hỗ trợ điều gì? | Không tự chứng minh điều gì? |
|---|---|---|
| Mã vận đơn, mã kiện | Tìm đúng hồ sơ vận chuyển hoặc đơn vị vật lý | Người cung cấp mã có quyền nhận |
| Mã nhận hàng hoặc OTP theo kênh đã đăng ký | Xác minh theo phương thức mà dịch vụ đã quy định cho phiên nhận | Quyền nhận thay hoặc quyền lấy các kiện ngoài phạm vi |
| Đối chiếu thông tin nhận diện được phê duyệt | Kiểm tra người đến lấy có khớp người được chỉ định | Kiện đã đủ điều kiện xuất hoặc nghĩa vụ COD đã hoàn thành |
| Hồ sơ ủy quyền | Ghi nhận ai cho phép ai nhận những kiện nào trong điều kiện nào | Người đang đứng tại quầy chính là người được nêu trong hồ sơ |
| Chữ ký xác nhận | Ghi nhận sự xác nhận của người nhận tại thời điểm bàn giao | Thay thế tất cả bước xác thực trước đó |
| Ảnh bàn giao được chính sách cho phép | Bổ sung chứng cứ về hàng và hoàn cảnh bàn giao cần thiết | Tự xác định danh tính hoặc thay thế bản ghi kiện, tiền và người thực hiện |

Mã dùng cho phiên nhận phải có vòng đời rõ ràng: phát hành, còn hiệu lực, đã dùng, hết hạn hoặc bị hủy. Không ghi nguyên mã bí mật vào nhật ký nghiệp vụ, ảnh chụp màn hình hoặc ghi chú tự do. Nhân viên thao tác qua công cụ được duyệt, không thu thập mã qua tài khoản cá nhân để “xác nhận hộ”.

Việc khách thay số điện thoại, đổi thông tin người nhận hoặc đổi người được ủy quyền là một quy trình thay đổi quyền, không phải thao tác sửa nhanh để khớp người đang chờ ở quầy. Thay đổi phải có căn cứ, người chịu trách nhiệm và đánh giá tác động đến những quyền đã phát hành.

## 4. Mô hình ủy quyền ở mức nghiệp vụ

Một hồ sơ ủy quyền đủ rõ cần trả lời được:

- Ai là chủ thể cấp quyền và họ được quyền cấp theo chính sách nào?
- Ai được nhận thay, bằng cách xác thực nào?
- Những kiện nào thuộc phạm vi? Có kiện nào bị loại trừ không?
- Quyền áp dụng tại điểm nào và trong khoảng thời gian nào, theo múi giờ nào?
- Cho phép một lượt nhận hay nhiều lượt cho phần kiện còn lại?
- Có được nhận một phần không và COD của phần đó được xác định ra sao?
- Quyền có còn hiệu lực không, đã được dùng cho kiện nào, bị thu hồi bởi ai và từ khi nào?

Ví dụ hồ sơ chỉ cho phép nhận K-A và K-B không bao gồm K-C, dù ba kiện cùng vận đơn. Việc bổ sung K-C cần một căn cứ cấp quyền mới hoặc điều chỉnh được phê duyệt, không được tự suy ra từ quan hệ gia đình, cùng địa chỉ hay đã nhận hàng nhiều lần.

### 4.1 Không trừ quyền ngay khi tra cứu hoặc quét thử

Nên phân biệt các mốc sau:

1. **Đã tra cứu:** tìm thấy hồ sơ hàng và quyền liên quan.
2. **Đã xác thực:** người đến lấy vượt qua kiểm tra áp dụng cho phiên này.
3. **Đã kiểm tra điều kiện:** quyền còn hạn, phạm vi khớp, kiện được xuất và nghĩa vụ thanh toán đáp ứng.
4. **Đang thực hiện bàn giao:** tập kiện được giữ cho một phiên xử lý, chưa kết luận đã giao.
5. **Đã bàn giao:** ghi nhận kiện thực tế đã xuất và bằng chứng tương ứng.

Khi một lượt bị hủy trước khi giao, quyền chưa dùng không được biến mất chỉ vì khách đã đọc mã hoặc nhân viên đã quét. Nếu chính sách buộc hủy mã sau một số tình huống, phải cấp lại bằng quy trình được duyệt; không để người vận hành tự tái kích hoạt bằng sửa trạng thái.

Ngược lại, khi bàn giao một kiện đã được xác nhận, không trả lại quyền nhận chính kiện đó chỉ vì ứng dụng hiển thị chậm. Một kiện được khách mang trả lại cần một nghiệp vụ tiếp nhận lại có bằng chứng riêng, không xóa dấu vết bàn giao cũ.

### 4.2 Thời điểm kiểm tra hiệu lực

Cần kiểm tra hiệu lực khi bắt đầu xử lý và ngay trước khi cho phép xuất hàng. Một hồ sơ hợp lệ lúc 17:59 nhưng hết hạn lúc 18:00 không tự động cho phép xuất lúc 18:01. Chính sách có thể định nghĩa thời gian giữ phiên, nhưng phải nói rõ mốc nào quyết định quyền nhận; không để nhân viên tự suy diễn thời gian gia hạn.

Nếu một quyền bị thu hồi trong lúc phiên đang mở, phiên phải được kiểm tra lại trước khi xuất. Khi việc thu hồi và xuất hàng xảy ra gần nhau, hồ sơ trung tâm phải xác định rõ sự kiện nào đã được chấp nhận trước, thay vì chỉ dựa vào đồng hồ thiết bị tại quầy.

## 5. Luồng nhận hàng hợp lệ tại quầy

Sơ đồ dưới đây mô tả luồng trực tuyến thông thường; nhánh chờ không đồng nghĩa đã giao và không cho phép tự bỏ bước xác thực. Tập kiện được chốt chỉ gồm phần đủ điều kiện nếu chính sách cho nhận một phần; nếu không còn kiện hợp lệ thì dừng lượt.

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu và danh sách kiện"] --> B["Kiểm tra tồn thực tế và trách nhiệm giữ hàng"]
    B --> C{"Xác thực đúng tư cách đạt?"}
    C -->|Không| W["Dừng hoặc chờ rà soát có lý do"]
    C -->|Có| D{"Quyền còn hiệu lực và bao phủ kiện?"}
    D -->|Không| W
    D -->|Có| E["Chốt tập kiện đủ điều kiện được phép xuất"]
    E --> F{"COD phải thu đã xác định và xác nhận đủ?"}
    F -->|Không| X["Chờ xác nhận hoặc xử lý chênh lệch tiền"]
    F -->|Có hoặc không phát sinh COD| G["Kiểm tra lại quyền và ngăn hai phiên cùng xuất"]
    G --> H{"Được chấp thuận xuất tại thời điểm này?"}
    H -->|Không hoặc chưa xác định| W
    H -->|Có| I["Bàn giao vật lý và ghi POD đúng tập kiện"]
    I --> J["Cập nhật từng kiện và phần quyền đã dùng"]
    J --> K["Đối chiếu tồn điểm, POD và bảng kê COD"]
```

### Bước 1: Xác định phạm vi yêu cầu

Nhân viên tra cứu bằng thông tin tối thiểu theo chính sách, hỏi người đến lấy nhận trực tiếp hay nhận thay và xác định các kiện họ đề nghị lấy. Giao diện chỉ hiển thị dữ liệu phù hợp với vai trò của nhân viên. Chưa đọc công khai tên, địa chỉ, số điện thoại hoặc danh sách kiện của khách khác tại quầy.

### Bước 2: Kiểm tra hàng đang thuộc trách nhiệm của điểm

Kiểm tra từng kiện:

- Có ghi nhận nhập đúng điểm và có thể tìm thấy trên kệ thực tế.
- Chưa bàn giao, chưa chuyển hoàn, chưa chuyển sang điểm khác.
- Không đang bị giữ để điều tra mất mát, hư hỏng hoặc tranh chấp.
- Không đang được một phiên khác xử lý theo cơ chế ngăn xuất trùng.

Quét xác định vị trí hoặc kiểm đếm hàng chỉ là sự kiện kho. Nó không phải bằng chứng người đến lấy đã được xác thực.

### Bước 3: Xác thực đúng tư cách

Với người nhận trực tiếp, áp dụng phương thức của dịch vụ. Với người nhận thay, kiểm tra cả hồ sơ ủy quyền và người được chỉ định. Ghi kết quả đạt hoặc không đạt cùng lý do nghiệp vụ đủ dùng, không đưa toàn bộ giấy tờ hay mã bí mật vào log.

Nếu thông tin không khớp hoặc người đến lấy không có bằng chứng được chấp nhận, dừng ở trạng thái cần bổ sung hoặc cần rà soát. Thái độ quen biết của nhân viên không phải một căn cứ thay thế.

### Bước 4: Chốt tập kiện thực tế và COD phải thu

Quét từng kiện dự kiến xuất, đối chiếu phạm vi quyền nhận, kiểm tra ngoại quan theo quy trình và giải thích những kiện chưa đủ điều kiện giao. Xác định nghĩa vụ COD cho tập kiện được phép xuất, không tự chia đều tiền của cả vận đơn.

Nếu COD chỉ được quản lý ở mức vận đơn và không có quy tắc phân bổ khi lấy một phần, chưa đủ dữ liệu để thu “phần tương ứng”. BA phải yêu cầu chính sách nghiệp vụ rõ ràng; không đặt ra công thức tạm để quầy tự quyết.

### Bước 5: Xác nhận thanh toán và bằng chứng

Người đến lấy được biết danh sách kiện và số tiền cần xác nhận. Hệ thống ghi nhận khoản thu theo phương thức thực tế, tham chiếu giao dịch, nhân viên và điểm thu. Với thanh toán không dùng tiền mặt, dùng trạng thái xác nhận từ kênh được duyệt; không chỉ dựa vào ảnh do người thanh toán đưa ra.

Bằng chứng giao nhận phải gắn với tập kiện được chốt. Nếu chính sách yêu cầu chữ ký hoặc ảnh, thu thập đúng phạm vi cần thiết và theo thông báo áp dụng. Việc xác nhận không được thực hiện thay cho khách.

### Bước 6: Bàn giao và hoàn tất hồ sơ

Chỉ cho xuất khi các điều kiện còn hiệu lực. Ghi nhận đúng kiện đã chuyển cho người nhận, thời điểm, người thực hiện, tư cách người nhận, căn cứ xác thực và tham chiếu COD. Cập nhật phần quyền đã dùng, phần quyền còn lại và trạng thái tổng hợp của vận đơn theo từng kiện.

Thiết kế phải giữ được sự nhất quán giữa thao tác vật lý và ghi nhận hệ thống. Nếu đã thu tiền nhưng chưa thể xác nhận bàn giao, tạo tình huống cần xử lý và đối chiếu tiền, không tự coi hàng đã giao. Nếu hàng đã thực sự ra khỏi quầy mà ghi nhận bị lỗi, báo sự cố có chủ sở hữu để đối chiếu chứng cứ, không lặng lẽ giao lại hoặc thu lại.

## 6. Trạng thái và quy tắc quyết định

Không cần nhồi toàn bộ quy trình vào một trường “trạng thái đơn”. Có thể quản lý các chiều độc lập:

| Chiều trạng thái | Giá trị minh họa |
|---|---|
| Kiện tại điểm | Đang lưu, đủ điều kiện xuất, đang xử lý bàn giao, đã bàn giao, tạm giữ, đã chuyển đi |
| Phiên xác thực | Chưa kiểm tra, đạt, không đạt, hết hiệu lực, cần rà soát |
| Quyền nhận thay | Có hiệu lực, dùng một phần, đã dùng hết, hết hạn, bị thu hồi |
| COD | Chưa thu, đã thu đúng, đang đối chiếu, đã hoàn tiền theo quy trình |
| Lượt đến lấy | Đang tiếp nhận, chưa đủ điều kiện, hủy trước bàn giao, bàn giao một phần, bàn giao đủ |

Tên gọi có thể khác trong hệ thống thực tế. Điều quan trọng là mỗi trạng thái có ý nghĩa và điều kiện chuyển cụ thể. “Đã dùng hết” không đồng nghĩa “hết hạn”; “xác thực đạt” không đồng nghĩa “đã bàn giao”; “COD đã thu” không đồng nghĩa “COD đã nộp về đơn vị vận chuyển”.

### Các bất biến nghiệp vụ

1. Một kiện không có hai lần bàn giao thành công đang có hiệu lực cho cùng một chặng nhận tại điểm.
2. Mỗi kết quả bàn giao chỉ bao gồm những kiện đã được kiểm tra và thực tế xuất trong lượt đó.
3. Quyền nhận phải bao phủ từng kiện tại thời điểm được phép xuất, không chỉ bao phủ mã vận đơn trên màn hình.
4. Số tiền phải thu dựa trên nghĩa vụ được chấp thuận của tập kiện thực giao; mọi miễn, giảm hoặc điều chỉnh phải có căn cứ riêng.
5. Lịch sử sự kiện không bị xóa để sửa sai. Điều chỉnh phải liên kết sự kiện gốc, lý do và người chịu trách nhiệm.
6. Không tự hạ chuẩn xác thực khi hàng chờ lâu, quầy đông hoặc mất kết nối.
7. Trạng thái tổng hợp của vận đơn không được che mất kiện chưa giao, phần quyền chưa dùng hoặc khoản tiền còn phải đối chiếu.

### Bảng quyết định tại thời điểm xuất

| Tình huống | Quyết định | Trạng thái/bằng chứng cần giữ |
|---|---|---|
| Người nhận trực tiếp đáp ứng phương thức, kiện hợp lệ, COD đủ | Cho phép bàn giao đúng tập kiện | Phiên xác thực, danh sách kiện, POD và khoản thu |
| Người nhận thay khớp hồ sơ nhưng một kiện ngoài phạm vi | Chỉ xử lý phần được phép nếu chính sách cho lấy một phần | Kiện bị loại và lý do; không tự mở rộng quyền |
| Quyền đã hết hạn hoặc bị thu hồi | Không xuất theo quyền đó | Kết quả từ chối và kênh xử lý tiếp được duyệt |
| Thông tin người đến lấy không khớp | Dừng, chuyển rà soát theo chính sách | Kết quả kiểm tra tối thiểu; không công khai dữ liệu người được nêu |
| Xác thực đạt nhưng kiện đang tạm giữ do hư hỏng | Chưa giao kiện đó | Lý do giữ, người xử lý và ảnh/chứng cứ hàng nếu cần |
| COD thiếu hoặc trạng thái thanh toán chưa xác nhận | Chưa xuất phần có nghĩa vụ chưa hoàn thành | Số phải thu, số đã xác nhận, chênh lệch và tham chiếu |
| Quyền hợp lệ nhưng một kiện đã giao trong lượt trước | Không giao lại kiện đó | Tham chiếu bàn giao trước; xem xét các kiện còn lại độc lập |
| Không xác minh được hiệu lực quyền do mất kết nối | Chưa cho xuất theo luồng trực tuyến thông thường | Yêu cầu đang chờ, tình trạng kết nối và đầu mối hỗ trợ |

Quản lý điểm có thể điều phối việc xử lý sai lệch, không mặc nhiên được bỏ qua các bất biến trên. Một quyết định ngoại lệ phải thuộc loại ngoại lệ đã được phê duyệt, có thẩm quyền rõ và đủ căn cứ; “quản lý đồng ý miệng” không phải một trạng thái hệ thống.

## 7. Nhật ký quét, POD và COD phải kể cùng một câu chuyện

### 7.1 Dấu vết tối thiểu cho một lượt

Ở mức nghiệp vụ, các bản ghi cần liên kết được:

- Mã sự kiện duy nhất và loại sự kiện, tránh lấy thời điểm làm khóa duy nhất.
- Mã kiện; mã vận đơn, mã lượt đến lấy hoặc mã lần giao nếu mô hình có sử dụng.
- Điểm, nhân viên, thiết bị hoặc kênh ghi nhận.
- Thời điểm xảy ra tại nguồn, thời điểm hệ thống nhận và múi giờ áp dụng.
- Tham chiếu phiên xác thực và hồ sơ ủy quyền, không phải giá trị bí mật.
- Kết quả, lý do không đạt, phạm vi kiện được chấp thuận hoặc từ chối.
- Tham chiếu bản ghi bàn giao, khoản thu và mọi điều chỉnh liên quan.

Một sự kiện “quét kiện” có thể là quét để tìm kệ, kiểm đếm, chuẩn bị xuất hoặc xác nhận xuất. BA phải yêu cầu phân loại rõ mục đích. Nếu tất cả cùng ghi “SCAN”, việc suy luận trách nhiệm và tiêu chí nghiệm thu sẽ thiếu căn cứ.

### 7.2 POD cho nhận tại điểm

POD, tức bằng chứng giao hàng, cần thể hiện tối thiểu theo chính sách: danh sách kiện thực giao, người nhận với tư cách trực tiếp hay nhận thay, nhân viên giao, điểm giao, thời điểm và căn cứ chấp thuận. Nếu một POD bao gồm nhiều kiện, từng kiện vẫn phải tra được mối liên hệ.

Không phải lúc nào cũng cần ảnh chân dung, ảnh giấy tờ hoặc bản sao giấy tờ. BA cần nêu dữ liệu nào thật sự cần để chứng minh trách nhiệm. Chỉ lưu “đã đối chiếu đạt theo phương thức X” có thể đủ cho một chính sách, trong khi dịch vụ khác có yêu cầu chứng từ được duyệt riêng. Không tự thêm yêu cầu chụp giấy tờ cho tất cả người đến lấy.

### 7.3 Đối chiếu COD theo hai lớp

- **Lớp bàn giao:** kiện đã giao có nghĩa vụ COD bao nhiêu, đã thu bao nhiêu và bằng phương thức nào?
- **Lớp nộp tiền:** số đã thu đã được ghi nhận vào bảng kê, bàn giao quỹ hoặc đối soát thanh toán đầy đủ chưa?

Khớp tiền ở lớp thứ nhất không bảo đảm lớp thứ hai đã hoàn thành. Ngược lại, lệch quỹ cuối ca không được dùng để tự sửa trạng thái giao hàng thành “chưa giao” nhằm làm khớp sổ. Cần giữ nguyên sự thật bàn giao và mở sai lệch tài chính có liên kết.

## 8. Xử lý các tình huống làm lệch trạng thái

### 8.1 Quét trùng và gửi lại sự kiện

Thiết bị có thể gửi lại cùng một sự kiện do không nhận được phản hồi. Hệ thống phải nhận diện bản gửi lại theo mã sự kiện và trả lại kết quả đã có, không trừ quyền hoặc tạo khoản thu lần nữa.

Hai lần quét cùng kiện nhưng có hai mã sự kiện khác nhau chưa chắc là trùng truyền thông. Một lần có thể là tra cứu, lần kia là xác nhận xuất. Với hai yêu cầu xác nhận xuất riêng cho kiện đã giao, phải chặn bàn giao lần hai và hiển thị căn cứ bàn giao trước. Không tạo POD hay biên lai COD mới chỉ vì có lượt bấm mới.

### 8.2 Cập nhật sai thứ tự

Thông báo xác thực, thanh toán và bàn giao có thể đến trung tâm không theo thứ tự nhân viên thao tác. Không xử lý bằng quy tắc “sự kiện đến sau thắng”.

- Sự kiện xác nhận bàn giao thiếu căn cứ liên kết phải vào diện chờ đối chiếu, không lập tức làm vận đơn thành đã giao đủ.
- Sự kiện quét kệ cũ đến muộn không đưa kiện đã giao trở lại trạng thái đang lưu.
- Bản ghi thu hồi quyền và bản ghi xuất gần nhau phải được đối chiếu theo thời điểm quyền được hệ thống có thẩm quyền chấp nhận, phiên bản quyền và quyết định xuất đã ghi nhận.
- Điều chỉnh đồng hồ thiết bị không đủ để thay đổi một quyết định quyền nhận đã được xác nhận ở trung tâm.

Đối chiếu sự kiện không có nghĩa mặc định đã có gian lận. Mục tiêu là phân biệt độ trễ dữ liệu, thao tác nhầm và sai lệch bàn giao thật để giao đúng người xử lý.

### 8.3 Hai quầy cùng xử lý một kiện

Hai nhân viên có thể đồng thời mở cùng vận đơn. Tại thời điểm chấp thuận xuất phải có một quyết định thống nhất cho kiện; phiên còn lại nhận thông báo kiện đang được xử lý hoặc đã giao. Việc cả hai phiên từng xác thực đạt không cho phép cả hai cùng hoàn tất.

Giữ phiên để tránh xử lý đồng thời không phải bàn giao thành công. Nếu phiên hết thời gian mà chưa xuất, cần cơ chế giải phóng theo chính sách và kiểm tra lại thực tế trước khi mở lượt mới. Không tự giải phóng rồi giả định kiện chắc chắn còn ở kệ.

### 8.4 Mất kết nối

Trong luồng thông thường của bài, khi không kiểm tra được hiệu lực quyền hoặc chưa biết quyết định xuất đã được chấp nhận, điểm nhận chưa được giao tiếp theo suy đoán. Nhân viên thông báo lý do, giữ yêu cầu chờ và chuyển đầu mối hỗ trợ; không đánh dấu “đã giao” chỉ để giảm hàng tồn.

Nếu doanh nghiệp có một quy trình ngoại tuyến riêng, BA phải có chính sách được phê duyệt về phạm vi dịch vụ, hiệu lực quyền, ngăn giao trùng, quản lý chứng cứ và đối soát sau kết nối. Không tự coi bản lưu cục bộ là quyền thay thế vì quyền có thể đã bị thu hồi ở nơi khác. Khi chưa có chính sách này, tiêu chí nghiệm thu mặc định là chưa xuất hàng.

Nếu đã thu tiền trước lúc mất kết nối, ghi nhận tình trạng chưa xác định và kiểm tra giao dịch theo tham chiếu, không yêu cầu trả thêm ngay. Nếu có bằng chứng hàng đã được giao trước khi mất phản hồi, xử lý sự cố đối chiếu và bảo toàn dấu vết; không dựng một lần bàn giao mới để bù cho bản ghi chưa thấy.

### 8.5 Khách đổi ý hoặc khiếu nại sau xác nhận

Khách dừng trước khi giao: hủy lượt theo điều kiện, giải phóng phần kiện chưa xuất và xử lý khoản tiền đã thu nếu có. Khách mang hàng trở lại sau khi nhận: mở nghiệp vụ tiếp nhận lại hoặc khiếu nại riêng, kiểm tra tình trạng hàng và điều kiện hoàn tiền; không xóa POD cũ hoặc khôi phục quyền như thể chưa từng nhận.

## 9. Sản phẩm mẫu: nhận thay một phần và lệch COD

### 9.1 Dữ kiện

Tất cả tên, mã và thời điểm sau là giả định. Thời gian dùng múi giờ Việt Nam, UTC+07:00.

- Đơn DH-840 có vận đơn VD-840 gồm K-840A, K-840B và K-840C.
- Ba kiện đã được nhập và đang do điểm PGN-17 giữ.
- Người nhận đăng ký là Mai. Theo chính sách giả định, Mai đã được xác minh qua kênh được phê duyệt khi cấp quyền cho Hương.
- Hồ sơ UQ-840-01 cho Hương nhận K-840A và K-840B tại PGN-17, có hiệu lực từ 08:00 đến trước 18:00 ngày 15/09/2026. K-840C không thuộc phạm vi.
- Chính sách cho phép nhận từng kiện; mỗi kiện được dùng quyền một lần. Nhận một phần không hủy quyền đối với kiện còn lại nếu quyền chưa hết hạn hoặc bị thu hồi.
- Nghĩa vụ COD đã được xác định riêng: A là 180.000 đồng, B là 120.000 đồng, C là 0 đồng. Tổng COD của vận đơn là 300.000 đồng. Không có phí nhận tại điểm và không có điều chỉnh.
- Hương phải được xác thực theo phương thức dành cho người nhận thay đã được doanh nghiệp duyệt. Bài không giả định chỉ biết tên hoặc có ảnh vận đơn là đủ.

### 9.2 Diễn biến hợp lệ

| Thời điểm | Sự kiện | Ý nghĩa |
|---|---|---|
| 10:00 | Hương yêu cầu nhận A và B | Mở lượt L-840-01, chưa xuất kiện |
| 10:02 | Xác thực người nhận thay đạt, quyền còn hạn | Chỉ đủ căn cứ về người và phạm vi A, B |
| 10:04 | A đủ điều kiện; B được tạm giữ do cần kiểm tra hư hỏng | Chốt tập thực giao chỉ có A theo chính sách nhận một phần |
| 10:05 | Thu tiền mặt 180.000 đồng, ghi tham chiếu TH-840-01 | Hoàn thành nghĩa vụ COD của A, chưa phải tiền của B |
| 10:06 | Chấp thuận xuất và bàn giao A, lập POD-840-01 | A đã giao; quyền cho A đã dùng, B còn trong phạm vi hiệu lực |
| 10:07 | Thiết bị gửi lại đúng sự kiện bàn giao A | Giữ kết quả cũ; không sinh POD hoặc khoản thu thứ hai |
| Cuối ca | Bảng kê có 180.000 đồng phải nộp nhưng tiền bàn giao quỹ chỉ có 170.000 đồng | Mở chênh lệch thiếu 10.000 đồng, không đảo kết quả đã giao A |

Trạng thái đúng sau lượt này:

- K-840A: đã bàn giao cho người nhận thay, liên kết UQ-840-01, TH-840-01 và POD-840-01.
- K-840B: tạm giữ, chưa bàn giao; quyền nhận B còn hiệu lực theo thời hạn nhưng chưa thể xuất do điều kiện kiện hàng.
- K-840C: chưa bàn giao; Hương không có quyền nhận theo UQ-840-01.
- VD-840: đã giao một phần, không phải đã giao đủ. Tổng COD đã thu là 180.000 đồng; nghĩa vụ chưa thu còn 120.000 đồng cho B.
- UQ-840-01: dùng một phần; phần A đã dùng, phần B chưa dùng. Mốc hết hạn vẫn giữ nguyên.
- Quỹ ca: phải đối chiếu thiếu 10.000 đồng so với khoản thu đã ghi. Khoản thiếu không làm phát sinh quyền thu thêm của Hương và không làm COD của B tăng thành 130.000 đồng.

Nếu B được gỡ tạm giữ và Hương quay lại trước khi hết hạn, phải mở lượt mới, kiểm tra lại quyền và xác thực theo chính sách; không tái dùng vô hạn phiên của lượt trước. Nếu quay lại sau hạn, không xuất B theo hồ sơ đã hết hạn. C không tự trở thành hợp lệ ở bất kỳ lượt nào chỉ vì cùng vận đơn.

### 9.3 Bằng chứng cần đối chiếu khi có khiếu nại

Giả sử có phản ánh “Hương đã lấy cả ba kiện”. Không chỉ nhìn trạng thái vận đơn. Cần đối chiếu:

1. Nhật ký nhập điểm và các sự kiện kho của A, B, C.
2. Phạm vi UQ-840-01 và kết quả xác thực gắn lượt L-840-01.
3. Tập kiện trên POD-840-01, đặc biệt không suy rộng từ chữ ký sang B và C.
4. TH-840-01 và bảng kê COD; 180.000 đồng phù hợp với A nhưng khoản thu một mình không chứng minh B, C chưa từng bị xuất sai.
5. Tồn thực tế, biên bản tạm giữ B và mọi lần bàn giao khác nếu có.

Chỉ kết luận sau khi các nguồn đủ căn cứ. Nếu hồ sơ ghi A nhưng kệ thiếu C, đó là sai lệch cần điều tra; không tự sửa POD thành A và C để làm khớp tồn.

### 9.4 Bộ quy tắc đầu ra và lý do thiết kế

Từ dữ kiện, diễn biến và kết quả trên, BA bàn giao bộ quy tắc sau cho vận hành và đội nghiệm thu. Bảng này áp dụng đúng chính sách giả định UQ-840-01, không mở rộng thành quy định cho mọi dịch vụ.

| Mã | Quy tắc đã chốt và đầu ra phải có | Vì sao chọn thiết kế này? |
|---|---|---|
| QT-01 | Tại PGN-17, chỉ Hương được xác thực đạt theo phương thức đã duyệt mới được xét nhận A, B trong thời hạn UQ-840-01; C bị loại khỏi tập xuất | Tách người, quyền và kiện để việc biết mã vận đơn hoặc nộp đủ tiền không mở rộng quyền nhận |
| QT-02 | Khi B tạm giữ, tập thực giao là A; POD-840-01 chỉ liệt kê K-840A, tư cách nhận thay, UQ-840-01, L-840-01, PGN-17, nhân viên thực hiện và thời điểm bàn giao; liên kết TH-840-01 | Chữ ký phải chứng minh đúng phạm vi bàn giao, không vô tình xác nhận cả ba kiện |
| QT-03 | TH-840-01 ghi tiền mặt đã thu 180.000 đồng cho A; UQ ghi A đã dùng, B chưa dùng; VD-840 giao một phần, còn COD của B 120.000 đồng | Quản lý theo kiện giữ được phần quyền còn lại và nghĩa vụ thu hộ chính xác, thay vì chia đều tiền hoặc đóng cả vận đơn |
| QT-04 | Bản gửi lại cùng sự kiện lúc 10:07 nhận kết quả cũ; số POD hợp lệ vẫn là một và số tiền đã thu vẫn 180.000 đồng | Phản hồi chậm của thiết bị không được biến thành bàn giao hoặc thu tiền lần hai |
| QT-05 | Cuối ca mở sai lệch thiếu quỹ 10.000 đồng, liên kết TH-840-01 và bảng kê ca; giữ nguyên A đã giao và chỉ rõ đầu mối đối chiếu quỹ | Phân biệt trách nhiệm nộp tiền với nghĩa vụ của người nhận; không bắt khách gánh một khoản thiếu sau bàn giao |

Nhánh biên được giữ riêng: nếu Hương quay lại nhận B khi UQ đã hết hạn thì chưa xuất B, dù A từng được giao hợp lệ. Hồ sơ của lượt trước vẫn nguyên vẹn; yêu cầu nhận B cần căn cứ còn hiệu lực theo quy trình được duyệt, không sửa thời hạn hoặc xóa POD để làm lại.

## 10. Tiêu chí nghiệm thu hướng vào vận hành

Các tiêu chí dưới đây là ví dụ cho chính sách giả định của bài. Khi triển khai cần thay bằng tên trạng thái và phương thức thực tế đã được duyệt.

| Mã | Điều kiện và thao tác | Kết quả phải quan sát được |
|---|---|---|
| AC-01 | Người nhận trực tiếp đáp ứng phương thức quy định, chọn kiện đủ điều kiện, thanh toán đúng | Chỉ kiện được chọn chuyển đã giao; tạo một POD và khoản thu tương ứng |
| AC-02 | Hương xác thực đạt với UQ-840-01 và yêu cầu nhận A, B, C | C bị loại vì ngoài phạm vi; không hiển thị C như kiện có thể xuất theo quyền này |
| AC-03 | Hương chỉ nhận A, chính sách cho nhận từng kiện | A đã giao; B chưa dùng quyền; vận đơn giao một phần; COD thu đúng 180.000 đồng |
| AC-04 | Hồ sơ hết hạn trước lúc chấp thuận xuất, dù phiên được mở khi còn hạn | Không cho xuất theo hồ sơ đó; lưu lý do và giữ trạng thái kiện chưa giao |
| AC-05 | Quyền bị thu hồi trước quyết định xuất của phiên đang mở | Phiên phải kiểm tra lại và từ chối xuất, không dựa vào màn hình cũ |
| AC-06 | Gửi lại cùng mã sự kiện bàn giao A sau thành công | Trả về kết quả đã ghi; số POD, số lần dùng quyền và tổng COD không tăng |
| AC-07 | Gửi yêu cầu bàn giao mới cho A đã giao | Không tạo lần bàn giao thành công thứ hai; có tham chiếu kết quả trước để xử lý |
| AC-08 | Sự kiện quét kệ của A xảy ra trước bàn giao nhưng đến sau | A không trở lại đang lưu; nhật ký vẫn giữ cả hai sự kiện với thời điểm tương ứng |
| AC-09 | Chỉ xác nhận thu 170.000 đồng cho A phải thu 180.000 đồng, chưa có điều chỉnh được duyệt | Chưa cho xuất A; hiển thị thiếu 10.000 đồng và không tự giảm COD |
| AC-10 | Tiền đã thu đúng và A đã giao, cuối ca thiếu quỹ 10.000 đồng | A vẫn đã giao; phát sinh hồ sơ chênh lệch quỹ, không phát sinh yêu cầu thu thêm khách |
| AC-11 | Mất kết nối trước khi kiểm tra được quyền hoặc chưa biết kết quả xuất | Không tự ghi giao thành công hay mở lượt thu mới; tạo yêu cầu chờ/đối chiếu đúng tình trạng |
| AC-12 | Hai quầy cùng muốn hoàn tất A | Chỉ một phiên được chấp thuận; phiên còn lại không xuất và không tạo khoản thu trùng |
| AC-13 | Khách đã xác thực nhưng hủy trước khi giao, chưa có khoản thu | Không dùng quyền cho kiện chưa giao; giải phóng phiên theo quy trình và lưu hủy lượt |
| AC-14 | Kiểm tra lịch sử trên giao diện nghiệp vụ thông thường | Có kết quả xác thực và tham chiếu, không có mã bí mật hay ảnh giấy tờ thu thập ngoài chính sách |
| AC-15 | Xác nhận bàn giao đến trước bản ghi căn cứ liên kết | Chuyển chờ đối chiếu theo quy tắc; không tự đánh dấu cả vận đơn đã giao đủ |

Ngoài kiểm tra màn hình, nghiệm thu cần đối chiếu số lượng kiện ở kệ, danh sách kiện trên POD, nhật ký quyền đã dùng và bảng kê COD. Một nút bấm báo thành công không đủ chứng minh trách nhiệm vật lý và tài chính đã đúng.

## 11. Bảo vệ thông tin mà vẫn đủ khả năng truy vết

Xác thực tại điểm nhận dễ tạo ra thói quen sao chụp quá nhiều. BA cần đưa giới hạn dữ liệu vào yêu cầu vận hành thay vì để nhân viên tự chọn.

- **Giới hạn khi tra cứu:** người chưa được xác thực không được xem lịch sử hoặc dữ liệu của người khác chỉ vì đọc được một mã.
- **Che thông tin phù hợp:** màn hình tại quầy và phiếu nội bộ dùng thông tin đã che bớt nếu đủ cho công việc; tránh đọc to thông tin nhận diện.
- **Chỉ lưu phần cần thiết:** ưu tiên kết quả kiểm tra, loại phương thức, người kiểm tra và tham chiếu hồ sơ. Bản sao giấy tờ chỉ được lưu nếu chính sách thực sự yêu cầu và có biện pháp quản lý tương ứng.
- **Phân quyền xem chứng cứ:** người giữ hàng cần biết có được giao hay không; không mặc nhiên được tải toàn bộ tài liệu nhận diện. Vai trò giải quyết khiếu nại được xem đúng phạm vi cần xử lý.
- **Quản lý thời hạn:** chốt thời hạn lưu theo mục đích, nghĩa vụ áp dụng và chính sách doanh nghiệp; không tự đặt một con số chung cho mọi loại chứng cứ.
- **Quản lý việc sử dụng:** không chuyển chứng cứ qua nhóm chat cá nhân; việc xem, tải hoặc điều chỉnh hồ sơ nhạy cảm cần có dấu vết theo chính sách.
- **Phản hồi vừa đủ:** khi từ chối, nêu điều kiện chưa đáp ứng và kênh bổ sung được duyệt, không đọc thông tin của chủ thể khác để người đến lấy tự “sửa cho khớp”.

Nhật ký cần đủ để trả lời “ai đã quyết định giao kiện nào theo quyền nào”, không cần trở thành kho chứa mật khẩu, mã xác nhận hoặc ảnh giấy tờ không có mục đích. Nhu cầu hỗ trợ khách không tự tạo quyền truy cập mọi dữ liệu.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| 1. Có mã vận đơn là cho nhận | Nhầm thông tin tra cứu với căn cứ nhận; người không có quyền có thể lấy hàng | Mã chỉ mở bước tra cứu giới hạn dữ liệu. Đối chiếu tư cách người đến lấy và phạm vi quyền theo phương thức của dịch vụ trước khi xét xuất |
| 2. Thấy A đã giao thì đóng VD-840 là giao đủ | Chỉ quản lý một trạng thái tổng; B, C còn ở điểm nhưng bị mất khỏi danh sách cần xử lý | Sai: đóng toàn bộ VD-840. Đúng: A đã giao, B tạm giữ, C chưa giao; tổng hợp vận đơn là giao một phần và giữ các nhiệm vụ tồn |
| 3. Quyền hợp lệ khi mở phiên thì cho dùng đến lúc nào cũng được | Không chốt mốc kiểm tra hạn và thu hồi; có thể xuất sau khi quyền đã mất hiệu lực | Kiểm tra lại ngay trước quyết định xuất. Ví dụ UQ hết hạn trước 18:00 thì yêu cầu chấp thuận lúc 18:01 bị từ chối theo chính sách của bài |
| 4. Mỗi lần gửi lại sự kiện lại lập POD và ghi thu tiền | Nhầm bản gửi lại với một nghiệp vụ mới; quyền bị trừ và COD bị ghi nhiều lần | Cùng mã sự kiện trả lại kết quả đã có. Với yêu cầu mới cho kiện đã giao, chặn xuất lần hai và dẫn tham chiếu POD cũ; không chỉ so mã kiện để bỏ mọi loại quét |
| 5. Sự kiện quét kệ đến sau thì đưa A về đang lưu | Dùng thứ tự nhận dữ liệu thay cho ý nghĩa sự kiện; tạo khả năng giao lại kiện đã xuất | Giữ thời điểm xảy ra và thời điểm nhận, loại quét và liên kết lượt. Quét kệ cũ chỉ bổ sung lịch sử; thiếu căn cứ bàn giao thì chờ đối chiếu, không ghi đè kết quả hợp lệ |
| 6. Thiếu quỹ 10.000 đồng thì thu thêm Hương hoặc tăng COD của B | Gộp sai lệch nộp quỹ với nghĩa vụ thu hộ của khách; sổ có vẻ khớp nhưng trách nhiệm bị chuyển sai | Giữ khoản thu A là 180.000 đồng, COD B là 120.000 đồng; mở hồ sơ thiếu quỹ 10.000 đồng gắn ca, người bàn giao quỹ và chứng từ |
| 7. Mất mạng thì dùng ảnh quyền cũ và chụp thêm giấy tờ để giao tạm | Tự hạ chuẩn kiểm tra hiệu lực, đồng thời thu thập dữ liệu quá mức; ảnh không chứng minh quyền chưa bị thu hồi | Khi chưa có quy trình ngoại tuyến được duyệt, giữ yêu cầu chờ và chưa xuất. Ghi kết quả tối thiểu, đầu mối xử lý và tham chiếu; không lưu mã bí mật hay bản sao giấy tờ ngoài chính sách |

## Bài thực hành

Các bài độc lập, không cộng dồn tiền hoặc trạng thái giữa các bài. Trong cả năm bài, dùng mã A, B, C viết tắt cho K-840A, K-840B, K-840C thuộc VD-840 của DH-840, đang do PGN-17 giữ nếu chưa được bàn giao. Chính sách giả định: UQ-840-01 cho Hương nhận A và B, không có C, từ 08:00 đến trước 18:00 ngày 15/09/2026, múi giờ UTC+07:00; kiểm tra hạn tại lúc chấp thuận xuất; cho lấy từng kiện, mỗi kiện một lần. COD riêng A 180.000 đồng, B 120.000 đồng, C 0 đồng; không có phí hoặc điều chỉnh khác. Không tự suy ra quyền từ số tiền khách mang đến.

1. **Chọn phạm vi và tiền thu.** Lúc 10:00, chưa kiện nào được giao hoặc thu tiền; UQ còn hiệu lực, chưa bị thu hồi; Hương xác thực đạt. B đang tạm giữ, Hương đề nghị nhận A và C và mang 300.000 đồng. A đủ các điều kiện khác để xuất. Đầu ra: bảng ba dòng A/B/C nêu được xét giao hay không và lý do, số COD cần thu nếu giao tập hợp lệ, trạng thái vận đơn và phần quyền còn lại sau bàn giao thành công.
2. **Quét trùng và trạng thái từng kiện.** Lượt L-840-01 đã giao A thành công, có POD-840-01 và TH-840-01 thu đủ 180.000 đồng; B tạm giữ chưa giao, C chưa giao và ngoài UQ. Lúc 10:07, thiết bị gửi lại cùng mã sự kiện bàn giao A hai lần. Đầu ra: số POD hợp lệ, tổng COD đã thu, phần quyền còn lại và một tiêu chí nghiệm thu chứng minh không phát sinh bàn giao hoặc khoản thu mới.
3. **Hạn của quyền khác kết quả xác thực.** Chưa kiện nào được giao hoặc thu tiền, A đủ điều kiện vật lý. Hương xác thực đạt lúc 17:59; đến 18:01 mới yêu cầu chấp thuận xuất A theo UQ-840-01. Đầu ra: quyết định xuất, trạng thái A, trạng thái quyền A, kết quả lượt đến lấy và lý do không được lấy kết quả xác thực cũ thay quyền còn hiệu lực.
4. **Đối soát hai lớp trách nhiệm.** A đã giao theo POD-840-01 và khoản thu tiền mặt TH-840-01 được xác nhận đủ 180.000 đồng. B, C chưa giao; không phát sinh khoản thu nào khác. Bảng kê cuối ca phải nộp 180.000 đồng nhưng thực nộp 170.000 đồng. Đầu ra: tính chênh lệch, chỉ rõ loại sai lệch, ba chứng cứ cần đối chiếu, đầu mối chịu trách nhiệm kiểm tra và những số liệu/trạng thái phải giữ nguyên.
5. **Thiết kế xử lý mất kết nối.** Chưa kiện nào được giao hoặc thu tiền; A ở kệ và không tạm giữ. Hương đã xác thực đúng nhưng mất kết nối trước khi kiểm tra được UQ hiện còn hiệu lực; PGN-17 không có quy trình ngoại tuyến được duyệt. Đầu ra: ba tiêu chí Given–When–Then cho lúc mất mạng, lúc kết nối lại thấy quyền hợp lệ và lúc kết nối lại thấy quyền bị thu hồi; thêm danh sách trường tối thiểu của hồ sơ chờ và cách đóng hồ sơ. Không thiết kế cách bỏ qua xác thực hoặc kiểm tra quyền.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Chọn phạm vi và tiền thu:** A được xét giao vì trong quyền và đủ điều kiện; B không giao vì không được đề nghị và đang tạm giữ; C không giao vì ngoài phạm vi UQ, dù COD của C là 0. Thu 180.000 đồng cho A, không thu toàn bộ 300.000 đồng. Sau khi A thực giao: vận đơn giao một phần; quyền A đã dùng, B chưa dùng và vẫn chịu thời hạn, thu hồi cùng điều kiện kiện hàng. Đem đủ tiền không tạo thêm quyền nhận.
2. **Quét trùng và trạng thái từng kiện:** Một POD hợp lệ, tổng COD 180.000 đồng; B chưa dùng quyền nhưng vẫn tạm giữ, C ngoài quyền. Tiêu chí: Given A đã bàn giao theo sự kiện được chấp nhận, When nhận lại cùng mã sự kiện hai lần, Then trả cùng kết quả, không tăng số POD, số lần dùng quyền hoặc tổng tiền thu. Đây là bản gửi lại cùng sự kiện chứ không phải hai lượt giao mới.
3. **Hạn của quyền khác kết quả xác thực:** Không xuất A theo UQ đã hết hạn. A chưa giao; quyền A chưa được dùng do bàn giao nhưng hồ sơ đã hết hiệu lực vì hết hạn; lượt ghi nhận chưa đủ điều kiện hoàn tất do hết hạn. Phiên 17:59 có thể giữ lịch sử kết quả xác thực đạt, nhưng không cấp quyền xuất lúc 18:01, vì chính sách lấy mốc chấp thuận xuất để kiểm tra hiệu lực.
4. **Đối soát hai lớp trách nhiệm:** Chênh lệch thực nộp trừ phải nộp là 170.000 − 180.000 = −10.000 đồng, tức thiếu quỹ 10.000 đồng, không phải thiếu COD của người nhận. Đối chiếu TH-840-01, bảng kê thu hộ của ca và biên bản/chứng từ bàn giao quỹ; dùng POD-840-01 để nối với kiện đã giao. Người phụ trách đối soát quỹ phối hợp quản lý ca và nhân viên thu để làm rõ. Giữ A đã giao, khách đã trả 180.000 đồng, COD chưa thu của B 120.000 đồng; không thu thêm khách hay chuyển thiếu quỹ sang B. Chỉ ghi kết luận trách nhiệm sau khi có đủ căn cứ.
5. **Thiết kế xử lý mất kết nối:** Có thể viết ba tiêu chí sau:
   - Given chưa biết hiệu lực quyền và chưa thu tiền, When mất kết nối trước kiểm tra, Then không xuất, không ghi giao thành công, không tự thu tiền dựa trên giả định sẽ xuất được; tạo yêu cầu chờ và thông báo kênh hỗ trợ đã duyệt.
   - Given kết nối đã phục hồi và hồ sơ chờ chưa bàn giao, When kiểm tra lại xác thực theo chính sách, quyền còn hạn/không bị thu hồi, A vẫn ở điểm, không có phiên khác đã xuất và COD được xác nhận đúng, Then tiếp tục luồng chấp thuận xuất, bàn giao và lập một POD; việc kết nối lại tự nó không làm A đã giao.
   - Given kết nối đã phục hồi, When kiểm tra thấy quyền bị thu hồi trước quyết định xuất, Then từ chối xuất theo quyền đó, ghi lý do và hướng dẫn quy trình cấp quyền hợp lệ; không sửa quyền cho khớp yêu cầu đang chờ.
   Hồ sơ chờ có mã hồ sơ, mã lượt, kiện yêu cầu, điểm/nhân viên, thời điểm và múi giờ, tham chiếu phiên xác thực, căn cứ quyền cần kiểm tra, tình trạng chưa thu/chưa giao, lý do chờ, đầu mối xử lý và kết quả đối chiếu sau phục hồi. Không ghi mã bí mật hoặc ảnh giấy tờ ngoài chính sách. Đóng chờ bằng kết quả tiếp tục hợp lệ, từ chối hoặc hủy có lý do, liên kết hồ sơ bàn giao nếu thực sự phát sinh; không xóa lịch sử chờ vì cần giải trình việc trì hoãn.

</details>

## Câu hỏi tự kiểm tra

1. Xác thực đúng người và kiểm tra quyền nhận khác nhau ở điểm nào? Vì sao một người đúng danh tính vẫn có thể bị từ chối xuất kiện?
2. Một lần quét kệ, một lượt đến lấy và một lần giao thành công có thể được coi là cùng một bản ghi không? Vì sao?
3. Nếu một POD có chữ ký nhưng không liệt kê kiện, có thể dùng nó để kết luận toàn bộ vận đơn đã giao đủ không?
4. Điều gì phải xảy ra khi sự kiện quét kệ cũ đến sau một bản ghi bàn giao hợp lệ? Có nên xóa sự kiện cũ không?
5. Vì sao COD đã thu đúng ở quầy chưa đủ để kết luận trách nhiệm tiền của ca đã hoàn thành?
6. Vì sao lưu nhiều ảnh giấy tờ hơn không tự làm quyết định bàn giao đáng tin hơn? Nhật ký thông thường nên giữ gì thay cho mã bí mật?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Người và quyền là hai điều kiện khác nhau.** Xác thực kiểm tra người đang làm thủ tục theo phương thức được chấp nhận; quyền nhận xác định người đó được lấy những kiện nào, tại đâu và trong thời hạn nào. Người đúng danh tính vẫn bị từ chối nếu quyền hết hạn, bị thu hồi hoặc không bao phủ kiện.
2. **Không nên gộp.** Quét kệ là sự kiện kho; lượt đến lấy là yêu cầu có thể thất bại hoặc hủy; lần giao thành công chứng minh đã chuyển kiện và trách nhiệm. Gộp chúng có thể trừ quyền ngay lúc tra cứu hoặc làm tăng giả số lần giao.
3. **Không.** Chữ ký thiếu danh sách kiện không chứng minh phạm vi đã nhận; cần nối POD với tập kiện và căn cứ bàn giao. Nếu còn thiếu liên kết phải đối chiếu, không suy rộng chữ ký thành đã giao mọi kiện.
4. **Giữ trạng thái đã giao và giữ lịch sử.** Sự kiện cũ được lưu với mục đích quét, thời điểm xảy ra và thời điểm nhận; không đưa kiện về đang lưu chỉ vì dữ liệu đến muộn. Xóa sự kiện có thể làm mất căn cứ giải thích chênh lệch lịch sử kho.
5. **Thu và nộp là hai lớp.** Khoản thu đúng xác nhận nghĩa vụ của người nhận đã hoàn tất cho tập kiện; ca còn phải nộp tiền hoặc đối soát thanh toán tương ứng. Thiếu ở bước nộp là sai lệch nội bộ cần điều tra, không tự mở lại nghĩa vụ trả của khách.
6. **Số lượng ảnh không thay thế căn cứ quyền nhận.** Ảnh có thể thừa dữ liệu nhưng vẫn không xác định quyền hiện còn hiệu lực. Nhật ký nên ghi loại phương thức, kết quả, tham chiếu phiên/quyền, người kiểm tra và thời điểm đủ truy vết; không lưu mã xác nhận bí mật hoặc tài liệu ngoài phạm vi được duyệt.

</details>

## Checklist nghiệm thu

- [ ] Xác định rõ trong mô hình đâu là đơn hàng, vận đơn, kiện, lượt đến lấy và lần giao; quét tra cứu không tạo lần giao thành công.
- [ ] Với người nhận trực tiếp và người nhận thay, chỉ rõ phương thức xác thực được duyệt; có ca từ chối khi người đến lấy không khớp.
- [ ] Hồ sơ quyền nêu chủ thể cấp, người được nhận, danh sách kiện, điểm, thời hạn/múi giờ và cách dùng quyền từng kiện hoặc một lượt.
- [ ] Có ca kiểm tra lại quyền ngay trước xuất, gồm hết hạn hoặc bị thu hồi sau khi đã mở phiên; màn hình cũ không đủ cho xuất.
- [ ] Khi cho lấy một phần, POD chỉ liệt kê kiện thực giao; vận đơn vẫn giao một phần và quyền của kiện còn lại không bị dùng nhầm.
- [ ] COD của tập kiện xuất được xác định bằng quy tắc được duyệt; chặn xuất khi còn thiếu tiền hoặc chưa xác nhận thanh toán, không tự chia đều COD vận đơn.
- [ ] Gửi lại cùng sự kiện không tăng POD, khoản thu hoặc số lần dùng quyền; yêu cầu mới cho kiện đã giao và hai quầy xử lý đồng thời không gây xuất lần hai.
- [ ] Quét kệ cũ đến muộn không đảo kiện đã giao; bản ghi bàn giao thiếu căn cứ liên kết vào diện chờ đối chiếu thay vì đóng toàn bộ vận đơn.
- [ ] Khi không có quy trình ngoại tuyến được duyệt, mất kết nối trước kiểm tra quyền không cho xuất; trường hợp đã thu hoặc chưa rõ kết quả phải đối chiếu tham chiếu, không thu lại mặc định.
- [ ] Lệch tiền cuối ca có hồ sơ, đầu mối và chứng từ riêng; không sửa POD hoặc thu thêm khách chỉ để khớp quỹ.
- [ ] POD nối được kiện, người nhận/tư cách, quyền, điểm, nhân viên, thời điểm và tham chiếu COD; điều chỉnh có căn cứ, không xóa lịch sử bàn giao.
- [ ] Giao diện và nhật ký chỉ chứa dữ liệu cần thiết; kiểm tra vai trò được xem chứng cứ, thời hạn lưu và việc không lưu mã bí mật/ảnh giấy tờ ngoài chính sách.

## Kết luận

Xác thực người đến lấy là một mắt xích của chuyển giao trách nhiệm, không phải một ô đánh dấu độc lập. Quyết định xuất hàng chỉ đáng tin khi gắn được người hợp lệ, quyền còn hiệu lực, kiện thực giao, nghĩa vụ COD và bằng chứng bàn giao. Khi có nhận một phần, quét trùng, sự kiện đến muộn, mất kết nối hoặc lệch tiền, vẫn phải bảo toàn các mối liên kết đó thay vì sửa một trạng thái tổng để làm hồ sơ trông có vẻ hoàn tất.

## Tài liệu tham khảo

1. [UPS — Trang chính thức](https://www.ups.com/)
   - Tra cứu mục hỗ trợ nhận hàng tại UPS Access Point của quốc gia và dịch vụ liên quan để xác định yêu cầu nhận hàng, nhận thay và thông tin phải xuất trình. Không lấy chính sách của một dịch vụ làm quy tắc chung cho mọi điểm nhận.
2. [NIST — Digital Identity Guidelines](https://pages.nist.gov/800-63/)
   - Tra cứu cách phân biệt bằng chứng danh tính, quá trình xác minh và xác thực để đặt tên yêu cầu đúng; tài liệu này không thay hợp đồng dịch vụ vận chuyển hoặc tự quy định giấy tờ phải thu tại quầy.
3. [GS1 — EPCIS](https://www.gs1.org/standards/epcis)
   - Tra cứu mô hình sự kiện truy xuất theo đối tượng, thời điểm, địa điểm và bối cảnh nghiệp vụ để thiết kế nhật ký kiện gắn quyết định bàn giao. Sự kiện quét không tự tạo quyền nhận; quy tắc quyền vẫn phải được doanh nghiệp phê duyệt.
