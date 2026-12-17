# Gia hạn giữ chỗ và xử lý các yêu cầu gia hạn đồng thời

> **Trọng tâm bài học:** Đặc tả gia hạn theo đúng quyền giữ, phiên bản nền và hạn đích để phân xử hai yêu cầu đồng thời cùng các công việc hết hạn. **Nguyên tắc cốt lõi:** Chỉ một chuyển đổi có hiệu lực trên cùng nền; gửi lại không tiêu thêm lượt, còn quyền đã hết hoặc đã thuộc đơn không được hồi sinh bằng gia hạn.

## Mục tiêu học tập

- Phân biệt quyền giữ, yêu cầu nghiệp vụ, lần truyền và quyết định để nhận diện đúng việc gửi lại.
- Thiết kế hợp đồng gia hạn có phạm vi, cửa thời gian, hạn đích, trần tuổi và giới hạn lượt kiểm chứng được.
- Phân xử gia hạn cạnh tranh với gia hạn khác, hết hạn, giải phóng và chấp nhận đơn bằng bằng chứng trước/sau.
- Đối chiếu lượng giữ, quyền dùng ưu đãi và tiền thu–hoàn mà không suy quyền này từ quyền khác.
- Viết tiêu chí nghiệm thu và phản hồi cho kết quả thành công, xung đột, từ chối hoặc chưa xác định.

## 1. Gia hạn giữ chỗ là thay đổi một quyền đang có, không phải cấp lại hàng

Khi khách sắp thanh toán, hệ thống có thể cho thêm vài phút để hoàn tất. Thao tác nhìn giống việc đổi một đồng hồ đếm ngược nhưng thực chất đang kéo dài khoảng thời gian một phần nguồn hàng không được hứa cho người khác. Nếu hai màn hình cùng bấm gia hạn, một bản tin bị gửi lại hoặc tiến trình hết hạn đang chạy, cách cộng thêm thời gian thiếu kiểm soát có thể làm hàng bị giữ quá lâu, giữ hai lần hoặc vừa được giải phóng vừa được báo còn thuộc khách cũ.

Câu hỏi nghiệp vụ của bài này là: **Trong những điều kiện nào một quyền giữ còn hiệu lực được kéo dài, kéo đến mốc nào, và kết quả nào phải được trả lại khi nhiều yêu cầu cùng tác động vào quyền đó?**

Gia hạn hợp lệ giữ nguyên danh tính và phạm vi quyền hàng. Nó không tự tăng số lượng, đổi kho, hồi sinh phần đã hết hạn hoặc kéo dài mọi quyền lợi khác của giỏ. Người phân tích cần đặc tả cả quyết định được phép lẫn bằng chứng của quyết định, không chỉ thêm nút “Giữ thêm”.

Các thời hạn và số tiền trong bài là giả định của cửa hàng minh họa. Một triển khai khác phải chốt chính sách riêng; không có mặc định rằng mọi lần mở màn hình trả tiền đều được cộng thêm năm phút.

## 2. Những đối tượng và mốc thời gian phải tách biệt

### 2.1. Quyền giữ, yêu cầu gia hạn và quyết định gia hạn

| Đối tượng | Câu hỏi được trả lời | Dữ liệu cần phân biệt |
| :--- | :--- | :--- |
| Quyền giữ hàng | Ai đang được dành bao nhiêu hàng từ nguồn nào? | Mã giữ, chủ thể/lần mua, mã hàng, nguồn, lượng còn hiệu lực, trạng thái, hạn hiện tại, phiên bản |
| Yêu cầu gia hạn | Người nào đề nghị kéo quyền nào đến đâu? | Mã yêu cầu, người thao tác, phạm vi, phiên bản nền, hạn đề nghị, lý do, thời điểm tiếp nhận |
| Quyết định gia hạn | Cửa hàng đã chấp thuận hay từ chối điều gì? | Kết quả, lý do, hạn trước/sau, phiên bản trước/sau, thời điểm chốt, chính sách áp dụng |
| Lần truyền yêu cầu | Một thông điệp đã được gửi/nhận bao nhiêu lần? | Mã lần truyền hoặc thông báo, liên kết tới cùng yêu cầu nghiệp vụ |
| Cam kết của đơn | Phần giữ đã được dùng để nhận đơn chưa? | Mã đơn, dòng/số lượng liên quan, quyết định chấp nhận và việc chuyển quyền |

Hai lần truyền không tạo hai quyền được gia hạn. Hai yêu cầu khác mã cũng chưa chắc là hai lần mua khác nhau hoặc được phép nối tiếp nhau.

### 2.2. Ít nhất sáu mốc có ý nghĩa khác nhau

- **Bắt đầu quyền giữ:** căn cứ tính giới hạn tuổi tối đa, không đổi theo mỗi lần mở lại màn hình.
- **Hạn hiện tại:** mốc mà quyền tạm hết hiệu lực nếu chưa được chuyển sang một cam kết khác.
- **Hạn đề nghị:** mốc tuyệt đối người gửi muốn đạt, không phải lời hứa đã có.
- **Thời điểm chốt quyết định tại nguồn có thẩm quyền:** dùng để xét điều kiện còn hạn theo quy ước đã công bố.
- **Thời điểm thiết bị gửi hoặc nhận phản hồi:** phục vụ trải nghiệm và truy vết, không thay mốc chốt tại nguồn.
- **Hạn tuyệt đối của chính sách:** trần tính từ lúc bắt đầu hoặc từ một căn cứ cố định khác, không tự trượt theo yêu cầu.

Trong chính sách ví dụ, quyền tạm có hiệu lực khi `thời_điểm_chốt < hạn_hiện_tại`; đúng bằng hạn thì không còn đủ điều kiện gia hạn. Tiến trình dọn dẹp chạy chậm không làm quyền đã quá hạn tiếp tục có hiệu lực. Ngược lại, phản hồi về màn hình sau hạn cũ không phủ nhận một quyết định gia hạn đã chốt hợp lệ trước đó.

Quy ước này phải do các bên dùng chung. Nếu bộ phận bán hàng xem “gửi trước hạn” là đủ nhưng dịch vụ tồn xem “chốt trước hạn” mới đủ, sẽ có lời hứa mà không có nguồn hàng bảo vệ.

## 3. Chốt hợp đồng gia hạn trước khi thiết kế giao diện

### 3.1. Một chính sách minh họa đủ để kiểm thử

Cửa hàng trong bài dùng hợp đồng sau cho giữ tạm trong checkout:

| Thành phần | Quy tắc giả định |
| :--- | :--- |
| Phạm vi | Một quyền giữ còn hoạt động, của đúng lần xác nhận mua; không bao gồm giữ theo đơn đã chấp nhận |
| Hạn ban đầu | Mười phút tính từ lúc cấp quyền |
| Thời điểm được xin thêm | Trong ba phút cuối trước hạn hiện tại |
| Mỗi lần chấp thuận | Kéo đến một hạn tuyệt đối cao hơn, tăng không quá năm phút so với hạn trước |
| Số lần chấp thuận tối đa | Hai lần cho cùng quyền và cùng vòng giữ; không tính lại khi đổi thiết bị |
| Tuổi tối đa | Hai mươi phút từ thời điểm bắt đầu bất biến |
| Người được yêu cầu | Người có quyền với lần mua; nhân viên hỗ trợ chỉ theo quyền hạn được cấp và có lý do lưu vết |
| Gia hạn quyền đã hết | Không cho phép; muốn mua lại phải đi qua một quyết định cấp quyền mới theo nguồn hiện tại |
| Tác động lượng | Không đổi lượng, nguồn hoặc số quyền giữ |
| Khi chưa nhận được kết quả | Giữ nguyên hạn đã được xác minh gần nhất, không tự coi đề nghị là thành công |

Đây chỉ là một lựa chọn có chủ đích. Cửa hàng có thể không cho gia hạn ở đợt mở bán khan hiếm, có thể cho một lần sau khi xác minh thanh toán đang xử lý, hoặc tách chính sách cho khách hỗ trợ. Điều bắt buộc là các nhánh đó được khai báo, không để một lời nhắn nội bộ hoặc một tên trạng thái thay thế điều kiện.

### 3.2. Các câu hỏi cần thống nhất

1. Giữ tạm nhằm giúp khách thực hiện bước nào, và kéo dài có gây đói nguồn cho người đang chờ không?
2. Những bằng chứng nào đủ để được xin thêm: đang hoạt động trên checkout, đã mở phiên trả tiền hay đã có quyền thu? Mỗi loại chứng minh được điều gì?
3. Giới hạn áp dụng theo quyền giữ, lần mua, khách hay nguồn hàng? Việc bỏ giỏ rồi tạo giỏ mới có được ưu tiên lại không?
4. Nhân viên có được vượt trần không? Nếu có, đó là một quyền ngoại lệ riêng, cần điều kiện và bằng chứng gì?
5. Khi một trong nhiều nguồn không gia hạn được, kết quả cho cả giỏ là gì?
6. Chính sách mới có làm ngắn quyền đã cấp theo chính sách cũ không, hay chỉ áp dụng cho quyết định tiếp theo?

Đừng dùng “khách còn đang thanh toán” như một điều kiện không thể kiểm chứng. Cần nêu loại bằng chứng, nguồn xác nhận, hiệu lực và hành vi khi không lấy được bằng chứng.

## 4. Mô tả yêu cầu theo hạn đích và phiên bản nền

### 4.1. Vì sao “cộng thêm năm phút” dễ gây tác động lặp?

Giả sử hạn đang là 09:10. Một yêu cầu “cộng năm phút” được truyền hai lần. Nếu mỗi lần nhận đều lấy hạn hiện tại cộng tiếp, kết quả có thể thành 09:20 dù khách chỉ được chấp thuận một lần. Nếu hai tab đều dựa trên 09:10, chúng có thể vô tình tiêu hết hai lượt hoặc kéo đến hai mốc khác nhau.

Một hợp đồng dễ giải thích hơn là: “Với quyền H-225, phiên bản 3 và hạn nền 09:10, đề nghị hạn mới 09:15”. Quyết định thành công xác nhận chuyển đúng từ nền đó sang phiên bản mới. Cách biểu diễn này không tự giải quyết cạnh tranh bằng phép thuật, nhưng làm ý định và điều kiện áp dụng rõ ràng.

Nếu giao diện chỉ có nút “Thêm năm phút”, lớp tiếp nhận phải quy đổi hành động thành một đề nghị cụ thể gắn với bản nền mà khách đang thấy. Không được mỗi lần gửi lại tự tính một hạn đích mới.

### 4.2. Nội dung tối thiểu của một yêu cầu

```text
Mã yêu cầu: EX-225-01
Mã lần mua: PI-225
Quyền giữ: H-225
Phạm vi: BT-500, kho A, 1 chiếc còn giữ tạm
Phiên bản nền: 3
Hạn nền: 09:10:00
Hạn đề nghị: 09:15:00
Lý do: thêm thời gian hoàn tất checkout
Người thao tác: khách có quyền với PI-225
```

Hạn đề nghị là dữ kiện đầu vào phải được giữ khi gửi lại. Nếu thay thành 09:20 trong cùng mã EX-225-01, đó là nội dung khác, không phải một lần thử truyền tương đương.

Danh tính người thao tác và quyền xem kết quả phải kiểm tra độc lập với mã yêu cầu. Biết mã giữ không đủ để kéo dài hàng của người khác hoặc đọc nội dung giỏ của họ.

### 4.3. Kết quả có cả quyết định gốc và thông tin hiện tại

| Nhóm thông tin | Nội dung |
| :--- | :--- |
| Nhận diện | Mã yêu cầu, mã giữ và phạm vi được phép hiển thị |
| Quyết định của yêu cầu | Chấp thuận, không đổi, từ chối, xung đột nền hoặc đang chờ xác định |
| Bằng chứng chuyển | Hạn trước/sau, phiên bản trước/sau, lúc chốt, số lượt đã dùng sau quyết định |
| Lý do | Hết hạn, vượt trần, không đúng phạm vi, không đủ quyền, nguồn bị chặn hoặc các lý do đã định nghĩa |
| Tình hình quyền hiện tại | Trạng thái và hạn đang có tại lúc đọc; tách khỏi kết quả của yêu cầu cũ |
| Cách tiếp tục | Dùng tiếp, tải lại nền, chờ đối chiếu hoặc xác nhận một lần mua mới |

Một EX-225-01 từng được chấp thuận vẫn có kết quả gốc là chấp thuận khi được hỏi lại sau khi đơn đã hình thành. Tuy nhiên, phần “hiện tại” phải nói quyền đã chuyển cho đơn, không phát lại câu “bạn còn năm phút để đặt” như thể đó vẫn là trạng thái mới nhất.

## 5. Cửa quyết định: kiểm tra lại ngay khi chốt

Một màn hình mở lúc còn hạn không phải giấy phép gia hạn vô thời hạn. Tại điểm chốt cần đánh giá trên dữ liệu có thẩm quyền:

1. Người gửi có quyền với lần mua và phạm vi quyền giữ không?
2. Yêu cầu này đã có kết quả chưa; nội dung có khớp yêu cầu đã nhận không?
3. Quyền còn ở trạng thái cho phép gia hạn, còn lượng hoạt động và chưa được chuyển cho đơn, giải phóng hoặc hủy chưa?
4. Phiên bản và hạn nền có còn đúng không?
5. Thời điểm chốt còn trước hạn, đồng thời nằm trong cửa được xin thêm không?
6. Hạn đích có cao hơn hạn nền, có nằm trong bước tăng và trần tuổi tối đa không?
7. Còn số lượt, thỏa chính sách về nguồn hàng và các điều kiện ngoại lệ đã khai báo không?
8. Khi chấp thuận, có thể ghi nhận một quyết định duy nhất cùng hạn mới, phiên bản mới và số lượt mới không?

Kiểm tra trước rồi ghi sau mà không bảo vệ kết quả trước thay đổi đồng thời là chưa đủ về nghiệp vụ. Giữa hai bước, quyền có thể đã được dùng để nhận đơn hoặc đã hết hiệu lực. Đặc tả phải yêu cầu **một kết quả hiệu lực duy nhất cho cùng nền quyền**, còn cơ chế kỹ thuật cụ thể thuộc thiết kế giải pháp.

```mermaid
flowchart TD
    A["Nhận yêu cầu và hạn đích bất biến"] --> B{"Người gửi có quyền trên phạm vi?"}
    B -- "Không" --> Z["Từ chối và không lộ kết quả ngoài quyền"]
    B -- "Có" --> C{"Mã yêu cầu đã được ghi nhận?"}
    C -- "Có" --> D{"Nội dung khớp bản gốc?"}
    D -- "Có" --> E["Trả quyết định gốc hoặc tình hình đang xử lý"]
    D -- "Không" --> F["Trả xung đột và không đổi quyền"]
    C -- "Chưa" --> G{"Còn quyền tạm và còn hiệu lực tại lúc chốt?"}
    G -- "Không" --> H["Từ chối theo trạng thái hoặc giới hạn"]
    G -- "Có" --> I{"Phiên bản và hạn nền còn đúng?"}
    I -- "Không" --> F
    I -- "Có" --> J{"Hạn đích bằng hạn hiện tại?"}
    J -- "Có" --> K["Ghi kết quả không đổi và không tiêu lượt"]
    J -- "Không" --> L{"Đủ cửa xin thêm, bước tăng, trần và lượt?"}
    L -- "Không" --> H
    L -- "Có" --> M["Chốt duy nhất hạn mới, nền mới và một lượt"]
    M --> N["Lưu bằng chứng và trả tình hình hiện tại riêng"]
    K --> N
    E --> N
```

Nếu hạn đích đúng bằng hạn hiện tại và phiên bản nền vẫn đúng, chính sách ví dụ cho kết quả `KHONG_DOI`, không tiêu lượt gia hạn và không đổi phiên bản. Hạn đích thấp hơn là đề nghị không hợp lệ, không tự biến thành thao tác rút ngắn. Nếu phiên bản nền đã cũ, trả xung đột nền trước; không che một thay đổi khác bằng kết quả “không đổi”.

## 6. Ma trận yêu cầu đồng thời và yêu cầu gửi lại

### 6.1. Những kết quả không được nhập làm một

| Tình huống | Kết quả nghiệp vụ | Điều không được xảy ra |
| :--- | :--- | :--- |
| Cùng mã yêu cầu, cùng nội dung, kết quả đã chốt | Trả lại cùng quyết định gốc; có thể kèm trạng thái hiện tại riêng | Cộng thêm hạn, tiêu thêm lượt hoặc tạo quyền mới |
| Cùng mã yêu cầu, nội dung khác | Báo xung đột nội dung; giữ quyết định đã có | Sửa hạn đích của yêu cầu cũ hoặc ghi đè lịch sử |
| Cùng mã, cùng nội dung, lần đầu đang chốt | Trả đang xử lý hoặc kết quả đã xác minh của chính yêu cầu đó | Thực hiện một gia hạn thứ hai vì chưa thấy phản hồi |
| Khác mã, cùng phiên bản nền, cùng hạn đích | Chỉ một chuyển đổi được chấp thuận trên nền đó; yêu cầu còn lại nhận xung đột nền, kèm hạn hiện tại đã đạt đích nếu đúng | Tính hai lượt vì có hai mã khác nhau |
| Khác mã, cùng nền nhưng hạn đích khác | Một quyết định thắng; yêu cầu sau phải đọc lại và được người dùng xác nhận theo nền mới nếu vẫn muốn tiếp tục | Tự ghép hai đề nghị hoặc tự chọn mốc dài nhất ngoài chính sách |
| Yêu cầu mới, nền mới, còn lượt và đủ điều kiện | Có thể chấp thuận như một quyết định tiếp theo | Mặc định từ chối mọi yêu cầu chỉ vì cùng khách đã xin trước |
| Yêu cầu đến đúng hạn hoặc sau hạn | Từ chối gia hạn theo quy ước của ca | Hồi sinh quyền cũ khi chưa có quyết định cấp mới |
| Quyền đã chuyển cho đơn | Báo không còn đối tượng giữ tạm để gia hạn; chỉ dẫn theo đơn | Đổi hạn đơn hoặc giải phóng hàng đã cam kết |

Với hai mã khác nhau cùng đích, có thể thiết kế cách trình bày thân thiện: “Quyền hiện đang được giữ đến 09:15; thao tác này không tạo thêm lần gia hạn”. Tuy nhiên, dữ liệu vẫn phải phân biệt quyết định của yêu cầu thứ nhất với xung đột nền của yêu cầu thứ hai. Không ghi hai bản chấp thuận độc lập rồi hy vọng tổng tiền không sai.

### 6.2. Một yêu cầu mới không được tự chạy lại trên nền mới

Nếu yêu cầu nền 3 đề nghị 09:15 gặp nền 4, máy khách không được tự thay nền thành 4 và tính thêm năm phút để “bảo đảm thao tác thành công”. Điều đó đã đổi ý định từ giữ đến 09:15 thành giữ đến 09:20, có thể tiêu lượt cuối mà khách chưa yêu cầu.

Lần xin tiếp theo phải là một quyết định mới có căn cứ: hiển thị hạn và giới hạn còn lại, xác nhận phạm vi, dùng mã yêu cầu mới và giữ đúng dữ kiện của lần đó. Cơ chế thử lại đường truyền và việc xin một quyền bổ sung là hai việc khác nhau.

### 6.3. Số lượng và nguồn không đổi theo gia hạn

Với quyền giữ ba chiếc, một chiếc đã giải phóng trước đó và hai chiếc còn hoạt động, một yêu cầu dựa trên nền cũ ba chiếc không được kéo dài lại chiếc đã thả. Phải nạp nền mới và nêu chính xác lượng còn giữ. Nếu chính sách chỉ cho gia hạn một phần, phần đó cần có phạm vi quyền riêng hoặc cách phân tách được truy vết; không giữ một hạn chung mơ hồ cho các phần có hiệu lực khác nhau.

Không được đổi từ kho A sang kho B trong một thao tác chỉ mang nghĩa gia hạn. Chuyển nguồn là một quyết định cấp phát khác, cần chứng minh giữ nguồn mới và kết thúc quan hệ nguồn cũ theo đúng quy tắc, không xóa dấu vết để làm giống một lần kéo thời gian.

## 7. Gia hạn cạnh tranh với hết hạn, giải phóng và chấp nhận đơn

### 7.1. Gia hạn thắng trước hạn cũ

Giả sử H ở phiên bản 3 hết hạn 09:10. Một gia hạn hợp lệ chốt lúc 09:09:59, chuyển sang phiên bản 4 với hạn 09:15. Bản công việc hết hạn được lập theo nền 3 không còn đủ điều kiện giải phóng H theo hạn 09:10.

Điều này không có nghĩa bỏ qua hết hạn. Nguồn có thẩm quyền phải kiểm tra trạng thái và hạn hiện hành. Nếu đến 09:15 quyền vẫn tạm, chưa được dùng và không có quyết định mới, nó vẫn phải kết thúc theo hạn hiện hành. Một công việc cũ có thể kích hoạt việc kiểm tra, nhưng không được mang quyền ghi đè một nền mới.

### 7.2. Hết hiệu lực trước khi gia hạn chốt

Nếu điểm chốt đã bằng hoặc vượt 09:10 mà chưa có gia hạn hiệu lực, yêu cầu không được chấp thuận chỉ vì tác vụ giải phóng vật lý chưa chạy. Quyền cũ không còn bảo đảm cho khách. Hệ thống có thể đề nghị xin giữ mới nếu còn hàng, nhưng phải phân biệt rõ quyết định mới đó với gia hạn.

Tương tự, khi khách chủ động bỏ giữ và quyết định giải phóng đã có hiệu lực, thông báo gia hạn muộn không được phục hồi quyền. Người khác có thể đã nhận chính nguồn đó.

### 7.3. Gia hạn cạnh tranh với chấp nhận đơn

Chấp nhận đơn có thể chuyển giữ tạm sang quyền phục vụ cam kết giao theo chính sách của cửa hàng. Sau khi chuyển, hạn checkout không còn là căn cứ giải phóng phần hàng đó. Nếu gia hạn và chấp nhận cùng tác động một nền:

- Gia hạn chốt trước: chấp nhận cần dùng nền mới hoặc chứng minh lại phạm vi hiệu lực; không tự thất bại mãi vì đã đọc nền cũ.
- Chấp nhận chốt trước: gia hạn trả “đã chuyển cho đơn”, không đổi lịch thực hiện đơn.
- Cả hai chưa xác định: không báo chắc chắn hai kết quả mâu thuẫn; cần đối chiếu quyết định có thẩm quyền.

Không bắt buộc mọi cửa hàng dùng cùng ranh giới chấp nhận, nhưng một đơn vị hàng không được vừa được chuyển cho đơn vừa được giải phóng cho khách khác từ cùng nền quyền.

### 7.4. Thanh toán và các quyền khác đến muộn

Khởi tạo phiên trả tiền chưa chứng minh đã thu. Có quyền thu cũng chưa đồng nghĩa có thể nhận đơn thiếu hàng. Nếu tiền thực sự đến sau khi giữ đã hết và hàng thuộc người khác, phải theo nhánh khôi phục hoặc bù đã chốt: xác minh đơn, hàng và tiền riêng; không lấy tiền đã đến để tước quyền hợp lệ của khách sau.

Gia hạn hàng không tự gia hạn hạn dùng mã, hiệu lực báo giá, lịch giao, quyền thu hay chương trình ưu đãi. Ngược lại, gia hạn phiên thanh toán cũng không mặc nhiên kéo dài giữ hàng. Một giao diện chỉ báo “mọi thứ được giữ thêm” khi có đủ quyết định của từng quyền liên quan.

## 8. Ví dụ hoàn chỉnh: hai tab, hai lượt gia hạn và một bình cuối

### 8.1. Dữ kiện và chính sách

- Mã bình BT-500 ở kho A còn một chiếc đủ điều kiện bán. H-225 dành chiếc đó cho lần mua PI-225 từ 09:00, hạn 09:10, phiên bản 3, chưa dùng lượt gia hạn.
- Chính sách dùng đúng bảng ở mục 3: cửa ba phút cuối, mỗi lần tăng tối đa năm phút, tối đa hai lần, tuổi tuyệt đối tối đa hai mươi phút.
- Khách mở tab T1 và T2. Cả hai đều thấy cùng H-225/nền 3/hạn 09:10.
- Giỏ dự kiến gồm hai áo 300.000 đồng/chiếc và một bình 200.000 đồng. Giảm cấp đơn 80.000 đồng được phân bổ 60.000 cho hai áo, 20.000 cho bình. Phí giao 30.000 đồng.
- Báo giá và quyền ưu đãi trong riêng ca này có hiệu lực đến 09:20, được bảo vệ bằng cơ chế riêng. Việc gia hạn H-225 không tạo hoặc kéo dài chúng. Hai áo có nguồn đủ và được kiểm tra, cấp quyền đúng lúc nhận đơn.
- Cửa hàng chỉ chấp nhận trọn giỏ khi mọi điều kiện bắt buộc còn hiệu lực. Hàng tách hai lần giao không làm tăng phí khách đã chốt. Trả hàng dùng phân bổ gốc, không tính lại ưu đãi; không hoàn phí giao trong ca.

### 8.2. Hai yêu cầu gia hạn cùng một nền

| Lúc chốt/nhận | Sự kiện | Quyết định và bằng chứng |
| :--- | :--- | :--- |
| 09:08:00 | T1 gửi EX-225-01, nền 3, đích 09:15 | Đủ cửa, còn lượt và chưa chạm trần; chấp thuận nền 3 → 4, hạn 09:10 → 09:15, lượt 0 → 1 |
| 09:08:01 | T2 gửi EX-225-02, cũng nền 3, đích 09:15 | Nền đã cũ; không tạo chuyển đổi. Trả xung đột nền và cho biết H hiện ở nền 4/hạn 09:15 |
| 09:08:02 | Phản hồi EX-225-01 bị mất; T1 gửi lại chính mã và dữ kiện | Trả quyết định chấp thuận của EX-225-01; lượt vẫn 1, hạn vẫn 09:15 |
| 09:10:00 | Công việc hết hạn lập theo nền 3 chạy | Không giải phóng theo nền cũ vì quyền hiện có nền 4/hạn 09:15 |
| 09:13:00 | Khách xem nền 4, chủ động gửi EX-225-03 đến 09:20 | Chấp thuận nền 4 → 5, lượt 1 → 2; chạm tuổi tối đa nhưng không vượt trần |
| 09:18:00 | Khách gửi EX-225-04, nền 5, muốn 09:25 | Từ chối vì hết lượt và vượt tuổi tối đa; vẫn nền 5, hạn 09:20 |

Tại mọi mốc trước khi chuyển quyền cho đơn, lượng giữ H-225 vẫn là một chiếc. Không có một quyền cho tab T1 và một quyền cho T2. Khách B hỏi mua bình trong khoảng quyền còn hiệu lực nhận kết quả không có nguồn tự do phù hợp, dù dữ liệu hiển thị cũ của B có thể vẫn ghi “còn một”.

### 8.3. Nhánh chính: nhận đơn hợp lệ trước hạn

Tại 09:19:59, nguồn có thẩm quyền chốt chấp nhận PI-225 thành O-225 khi H-225 còn hiệu lực và các điều kiện áo, giá, ưu đãi, thanh toán theo mô hình cửa hàng đều đủ. Quyền bình chuyển từ giữ tạm sang phục vụ đơn, không tạo một lần giữ thứ hai. Một khoản thu thành công PAY-225 là 750.000 đồng.

```text
Tiền áo trước giảm = 2 × 300.000 = 600.000
Tiền bình trước giảm = 200.000
Giảm phân bổ cho áo = 60.000 -> mỗi áo thực trả 270.000
Giảm phân bổ cho bình = 20.000 -> bình thực trả 180.000
Tiền hàng thực trả = 540.000 + 180.000 = 720.000
Tổng phải trả và đã thu = 720.000 + 30.000 = 750.000
```

Đến 09:20, công việc hết hạn checkout không được thả chiếc bình của O-225. Kết quả hết hạn phải đọc được rằng giữ tạm đã được tiêu dùng/chuyển sang cam kết, thay vì chỉ so giờ với hạn cuối.

Đơn giao hai áo ở lần S1 và bình ở lần S2. Khách trả một áo đủ điều kiện. Quyết định hoàn là 270.000 đồng theo phần giảm đã chốt; giao dịch hoàn thành công một lần cho nghĩa vụ đó. Thu ròng còn 480.000 đồng, bằng áo khách giữ 270.000 + bình 180.000 + phí 30.000. Hai lần gia hạn không làm đổi giá bình, tạo thêm phí hoặc thay tiền hoàn.

### 8.4. Nhánh độc lập: hạn thắng trước khi nhận đơn

Giữ nguyên dữ kiện trước 09:20 nhưng thay kết quả cạnh tranh: không có chấp nhận hiệu lực trước hạn. H-225 hết hiệu lực tại 09:20; sau giải phóng, B có thể được cấp quyền mới theo nguồn thực tế. Tại 09:20:03 mới nhận bằng chứng đã thu 750.000 của A.

Không được khôi phục H-225 hoặc tự tạo O-225 trọn giỏ khi bình đã thuộc B. Cần xác minh yêu cầu nhận đơn thực sự chưa chấp nhận; phân loại khoản tiền, thông báo đúng điều chưa hoàn tất và xử lý bù theo chính sách. Nếu không nhận đơn và đã thu 750.000, nghĩa vụ hoàn của nhánh này là 750.000, không phải 270.000 của nhánh trả áo ở trên. Khi hoàn đang chờ, giữ trạng thái và hạn mức nghĩa vụ; nhận lặp kết quả không tạo thêm khoản hoàn.

Hai nhánh không cộng dồn. Bài toán phải chọn đúng sự thật đã chốt của hồ sơ để đối chiếu.

### 8.5. Bản bàn giao quyết định tối thiểu

| Nội dung phải chứng minh | Căn cứ của ca |
| :--- | :--- |
| Vì sao còn giữ tại 09:12? | EX-225-01 chấp thuận trước hạn cũ, nền 4/hạn 09:15 |
| Vì sao không tiêu hai lượt lúc 09:08? | EX-225-02 xung đột nền; gửi lại EX-225-01 là phát lại quyết định |
| Vì sao không giữ đến 09:25? | Trần 09:20 và tối đa hai lượt đã dùng, có kết quả từ chối rõ |
| Vì sao hết hạn 09:10 không giải phóng? | Công việc cũ không khớp nền/hạn hiện hành |
| Vì sao đồng hồ 09:20 không thả hàng đã có đơn? | Có quyết định chuyển quyền sang O-225 trước hạn trong nhánh chính |
| Vì sao hoàn một áo 270.000? | Phân bổ gốc của O-225 và nghĩa vụ trả hàng, không liên quan số lượt gia hạn |
| Vì sao nhánh thu muộn có nghĩa vụ khác? | Chưa có đơn hợp lệ; khoản thu phải xử lý riêng, không nhập với hậu mãi nhánh chính |

### 8.6. Vì sao chọn những ranh giới thiết kế này?

1. **Gắn hạn đích với nền bất biến:** EX-225-01 mô tả mong muốn giữ đến 09:15 trên nền 3, không phải lệnh cộng thời gian mỗi lần truyền. Nhờ đó phát lại phản hồi không kéo thành 09:20 hoặc tiêu lượt thứ hai.
2. **Tách quyết định gốc khỏi tình hình hiện tại:** T1 vẫn tra được quyết định đã thắng sau khi O-225 hình thành, nhưng màn hình không hứa lại một quyền checkout đã chuyển. Cùng kết quả lịch sử không có nghĩa cùng câu hướng dẫn tiếp tục.
3. **Chuyển quyền thay vì tạo quyền mới cho đơn:** Bình cuối chỉ có một nguồn bảo vệ. Liên kết H-225 → O-225 giải thích vì sao công việc hết hạn cũ không thả bình, đồng thời ngăn việc trừ giữ hai lần khi chấp nhận.
4. **Tách phạm vi thời gian khỏi giá và tiền:** Hai lượt gia hạn chỉ đổi thời gian của bình. Phân bổ áo 270.000/chiếc và nghĩa vụ hoàn dựa trên đơn đã chốt; nhánh chưa nhận đơn hoàn 750.000 được đối chiếu độc lập, không trộn với hoàn áo 270.000.

Đầu ra bàn giao của ca gồm chính sách ở mục 3, nhật ký quyết định tại 8.2, phép tính của nhánh chính, hồ sơ ngoại lệ 8.4 và bảng bằng chứng 8.5. Để kiểm tra tính đầy đủ, người nhận phải dựng lại được cả kết quả thắng lẫn kết quả không tác động: EX-225-02 không tiêu lượt; công việc nền 3 không thả hàng; EX-225-04 không vượt trần; thông báo hoàn lặp không tăng tiền.

## 9. Nhiều quyền giữ và các trường hợp biên

### 9.1. Giỏ có nhiều kho, nhiều hạn

Một giỏ có H-A hạn 10:10 và H-B hạn 10:12 không thể được mô tả bằng việc lấy hạn dài nhất. Nếu muốn giữ toàn giỏ đến 10:15, cần xác định cả hai có được kéo dài không. Cửa hàng phải chọn rõ:

- Chỉ công bố thành công cho toàn giỏ khi mọi quyền bắt buộc đã đủ hiệu lực đến đích, có cách xử lý kết quả từng phần; hoặc
- Cho phép kết quả từng phần, nhưng giao diện và bước nhận đơn chỉ ra chính xác phần nào còn giữ, phần nào không, không hứa “toàn bộ đã gia hạn”.

Việc một quyền không gia hạn được không tự cho phép hủy các quyền khác, trừ khi có một quyết định bù theo hợp đồng và được ghi nhận. Không “rollback đồng hồ” bằng cách xóa lịch sử gia hạn đã chốt.

### 9.2. Nguồn bị khóa chất lượng khi đang giữ

Một quyền còn hạn nhưng lô hàng vừa bị chặn không còn là căn cứ chắc chắn để nhận đơn. Gia hạn thời gian không làm lô đạt chất lượng. Phải áp dụng chính sách thiếu bảo đảm: tìm nguồn thay hợp lệ, hỏi khách phương án hoặc xử lý không thể đáp ứng; không kéo dài để che sự cố.

### 9.3. Nhân viên hỗ trợ xin vượt chính sách

Nhân viên không nên được nhập một hạn tùy ý chỉ nhờ có màn hình sửa dữ liệu. Nếu doanh nghiệp cho ngoại lệ, cần một loại quyết định riêng: ai được duyệt, vượt giới hạn nào, ảnh hưởng nguồn nào, lý do, hạn tối đa và bằng chứng trao đổi với khách. Không sửa ngược `started_at` để né giới hạn tuổi, không đặt lại số lượt về không.

### 9.4. Kết nối gián đoạn và kết quả chưa rõ

Nếu máy khách hết thời gian chờ, phải hỏi lại cùng yêu cầu hoặc đọc kết quả có thẩm quyền. Trong khi chưa rõ, đồng hồ không được chạy theo hạn đề nghị chưa chấp thuận. Cũng không báo chắc “không gia hạn” rồi tự xin quyền mới, vì yêu cầu gốc có thể đã thành công.

Khi nguồn xác nhận không truy cập được, chính sách phải quy định tiếp tục theo bằng chứng nào hoặc tạm chặn việc nhận đơn. “Không thấy lỗi” không phải bằng chứng còn quyền hàng.

### 9.5. Đồng hồ, múi giờ và thông báo cũ

Dữ liệu phải có mốc có thể so sánh nhất quán; thiết bị hiển thị giờ địa phương được nhưng không tự quyết hiệu lực. Đồng hồ máy khách chạy chậm hoặc vừa đổi múi giờ không mở thêm quyền. Thông báo gia hạn thành công tới sau thông báo đã nhận đơn không được kéo giao diện về checkout đang giữ tạm.

## 10. Dữ liệu, giao diện và dấu vết cần bàn giao

### 10.1. Một bản ghi quyết định minh họa

```json
{
  "request_id": "EX-225-01",
  "purchase_intent_id": "PI-225",
  "hold_id": "H-225",
  "scope": {"sku": "BT-500", "warehouse": "A", "quantity": 1},
  "base_version": 3,
  "requested_expiry": "09:15:00",
  "decision": "APPROVED",
  "previous_expiry": "09:10:00",
  "effective_expiry": "09:15:00",
  "result_version": 4,
  "extension_count_after": 1,
  "policy_version": "CHECKOUT-HOLD-01",
  "decided_at": "09:08:00"
}
```

Các giờ trong ca được rút gọn và xét trong cùng một ngày, cùng múi giờ của cửa hàng; đây không phải đặc tả định dạng thời gian để tích hợp. Bản dữ liệu thật cần giữ đầy đủ ngày và quy ước múi giờ, định danh chủ thể, căn cứ kiểm tra và liên kết sự kiện phù hợp. Không đưa thông tin thẻ, mật khẩu hoặc dữ liệu thanh toán bí mật vào lý do gia hạn.

### 10.2. Giao diện phải nói đúng mức chắc chắn

| Tình hình | Cách trình bày có ý nghĩa |
| :--- | :--- |
| Đang gửi đề nghị | “Đang kiểm tra gia hạn”; vẫn phân biệt hạn đã xác minh với hạn đề nghị |
| Chấp thuận | Hiển thị hạn hiệu lực cùng phạm vi; không chỉ “thành công” chung chung |
| Tab khác đã đổi nền | Hiển thị hạn hiện tại và việc thao tác này không cộng thêm lượt |
| Hết lượt hoặc chạm trần | Nói rõ không còn được xin thêm theo chính sách, không tự kích hoạt vòng gửi nền |
| Hết quyền giữ | Không còn hứa hàng; hướng dẫn kiểm tra lại nguồn hoặc phương án khác |
| Quyền đã thuộc đơn | Điều hướng theo đơn đã được xác minh, không mời gia hạn checkout |

Vô hiệu hóa nút sau khi bấm giúp trải nghiệm nhưng không thay thế kiểm soát tại điểm quyết định. Hai thiết bị hoặc một lần truyền lại vẫn có thể gửi tới nguồn dù nút trên một màn hình đã bị khóa.

### 10.3. Nhật ký cần trả lời được những câu hỏi nào?

- Quyền nào đã đổi hạn, trước và sau bao nhiêu, do yêu cầu nào?
- Trước khi chấp thuận còn đủ điều kiện nào và áp dụng phiên chính sách nào?
- Hai yêu cầu cạnh tranh nhận kết quả khác nhau vì nền thay đổi ra sao?
- Một thông báo hết hạn không tạo tác động vì đã có gia hạn hay vì quyền đã chuyển cho đơn?
- Giữ mới sau khi hết hạn có danh tính và nguồn riêng nào, có bị nhầm là khôi phục quyền cũ không?
- Khoản tiền tới muộn thuộc lần mua nào; nghĩa vụ xử lý còn mở bao nhiêu?

Báo cáo vận hành có thể theo dõi số yêu cầu, số chấp thuận, số lượt thực sự đổi hạn, thời gian giữ và ngoại lệ. Không đồng nhất số bản tin nhận được với số lần được gia hạn. Cũng không dùng tỷ lệ gia hạn cao làm mục tiêu bất chấp việc hàng bị chiếm chỗ lâu mà không hình thành đơn.

## 11. Các bất biến và tiêu chí nghiệm thu

### 11.1. Bất biến cần kiểm tra bằng dữ kiện

```text
Gia hạn thành công không đổi lượng giữ, nguồn giữ và chủ thể của quyền.
Hạn mới > hạn cũ, trừ kết quả KHONG_DOI đã định nghĩa rõ.
Hạn mới <= trần tuổi tuyệt đối của chính sách áp dụng.
Số lượt tăng đúng 1 cho mỗi quyết định thực sự chấp thuận đổi hạn.
Cùng yêu cầu và cùng nội dung không tạo thêm lần đổi hạn.
Một nền quyền không sinh hai chuyển đổi hiệu lực cạnh tranh.
Quyền đã hết, đã thả hoặc đã chuyển cho đơn không bị hồi sinh bằng gia hạn.
Gia hạn hàng không tự tạo hoặc sửa giao dịch thu/hoàn hay ưu đãi.
```

“Không tăng lượng giữ” chưa đủ để chứng minh đúng. Một triển khai có thể giữ đúng một chiếc nhưng kéo hạn không giới hạn, tiêu lượt hai lần hoặc báo hàng cho sai chủ thể. Cần đối chiếu cả quyền, thời gian, danh tính yêu cầu và trạng thái cam kết.

### 11.2. Bộ tiêu chí nghiệm thu minh họa

| # | Cho trước | Khi | Kết quả phải quan sát được |
| :--- | :--- | :--- | :--- |
| 1 | Hạn 09:10, nền 3, còn lượt, thời điểm chốt 09:08 | Xin đến 09:15 | Một chấp thuận, nền 4, lượt tăng một, lượng không đổi |
| 2 | EX-01 đã có kết quả | Gửi lại cùng mã/nội dung | Cùng quyết định gốc, không tăng hạn hoặc lượt |
| 3 | EX-01 đề nghị 09:15 đã có | Dùng lại mã nhưng đổi đích 09:20 | Xung đột nội dung; không sửa quyền |
| 4 | Hai mã khác nhau cùng nền 3, cùng đích 09:15 | Xử lý cạnh tranh | Một chấp thuận; yêu cầu kia có xung đột nền, không tiêu lượt thứ hai |
| 5 | Hai mã cùng nền nhưng khác đích | Một quyết định đã thắng | Yêu cầu còn lại không tự chạy lại trên nền mới |
| 6 | Quyền đã dùng đủ hai lượt | Xin thêm lần nữa | Từ chối, giữ nguyên hạn, phiên bản và lượng |
| 7 | Chưa tới cửa ba phút cuối | Xin gia hạn | Kết quả theo điều kiện từ chối đã khai báo, không ngầm giữ thêm |
| 8 | Thời điểm chốt đúng bằng hạn hiện hành | Xin gia hạn | Không được coi còn hạn chỉ vì gửi sớm hoặc tác vụ dọn chưa chạy |
| 9 | Gia hạn đã chốt trước hạn cũ | Công việc hết hạn nền cũ chạy | Không thả hàng theo nền cũ; vẫn có cách hết hạn theo nền hiện tại |
| 10 | Quyền đã chuyển cho đơn | Yêu cầu gia hạn hoặc hết hạn checkout tới | Không sửa lịch đơn hoặc giải phóng hàng cam kết |
| 11 | Hết quyền cũ và B đã giữ món cuối | Tiền của A tới muộn | Không cướp quyền của B; đối chiếu và xử lý tiền riêng |
| 12 | Hàng gia hạn được nhưng mã giảm đã hết | Nhận đơn | Không giữ nguyên ưu đãi bằng suy luận từ hạn hàng; áp dụng quyết định riêng |
| 13 | Giỏ có hai quyền, chỉ một quyền được gia hạn | Hiển thị kết quả | Không công bố toàn giỏ đã giữ đến hạn chung |
| 14 | Yêu cầu đã được chốt nhưng phản hồi mất | Khách tải lại | Khôi phục được quyết định; không tự cấp giữ mới hoặc thu thêm |
| 15 | Người không có quyền biết mã H | Gửi yêu cầu hoặc đọc kết quả | Từ chối theo quyền, không lộ dữ liệu ngoài phạm vi |
| 16 | Đúng nền và hạn đích bằng hạn hiện tại | Yêu cầu không đổi | Không tiêu lượt, không đổi nền và không diễn giải thành thêm thời gian |

Nên bổ sung ca trả quyền từng phần, lô bị cách ly và thay đổi chính sách khi hệ thống thật hỗ trợ các nhánh đó. Mỗi tiêu chí phải nêu được trạng thái trước/sau và bằng chứng; chỉ kiểm tra thông báo “gia hạn thành công” là chưa đủ.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Mỗi lần nhận bản tin đều cộng năm phút | Truyền lại kéo dài ngoài ý định | Giữ mã yêu cầu, dữ kiện bất biến và quyết định gốc; đề nghị hạn tuyệt đối |
| Hai yêu cầu khác mã luôn được tính hai lượt | Hai tab tiêu hết quyền hoặc kéo hạn gấp đôi | Gắn nền và chỉ chốt một chuyển đổi trên cùng nền |
| Gửi trước hạn thì mặc nhiên được chấp thuận | Mạng chậm biến quyền đã mất thành lời hứa mới | Chọn điểm thời gian có thẩm quyền và xét lại tại lúc chốt |
| Chỉ cần tác vụ dọn chưa chạy là còn giữ | Hàng đã quá hạn vẫn được dùng nhận đơn | Phân biệt hiệu lực với việc dọn trạng thái vật lý |
| Sửa thời điểm bắt đầu mỗi lần gia hạn | Trần tuổi tối đa trở thành vô hạn | Giữ căn cứ tuổi bất biến và lưu lần thay đổi riêng |
| Tác vụ hết hạn cũ chỉ nhìn mã giữ | Thả hàng sau khi đã gia hạn hoặc đã thuộc đơn | Kiểm tra nền, hạn và trạng thái hiện hành trước tác động |
| Gia hạn cả lượng ban đầu khi một phần đã thả | Phục hồi phần hàng có thể đã thuộc khách khác | Chốt phạm vi còn hoạt động trên nền mới |
| Tiền đến là tự kéo lại giữ cũ | Hai khách cùng được hứa một món cuối | Tách quyết định đơn, quyền hàng và tiền; cấp mới chỉ nếu nguồn cho phép |
| Gia hạn hàng đồng nghĩa giữ giá và mã | Cam kết ưu đãi hết hiệu lực hoặc vượt hạn mức | Có quyết định riêng cho từng quyền, trình bày phần không đủ |
| Máy khách tự sửa nền và xin thêm sau xung đột | Một bấm trở thành nhiều quyết định chưa được xác nhận | Đọc lại, giữ mục tiêu cũ và chỉ tạo ý định mới khi khách yêu cầu |
| Một quyền trong giỏ thành công thì báo toàn giỏ thành công | Đến lúc nhận đơn mới lộ phần không còn bảo vệ | Hợp đồng tập quyền và kết quả từng phần rõ ràng |
| Dùng nút bị khóa thay cho kiểm soát nguồn | Thiết bị khác hoặc lần gửi lại vẫn gây đổi hạn | Nút chỉ hỗ trợ giao diện; bảo vệ quyết định tại nguồn có thẩm quyền |

## Bài thực hành

### Bài 1. Hai tab xin cùng hạn

**Dữ kiện:** H-X giữ hai chiếc tại kho A, nền 7, hạn 14:10, lượt đã dùng 0. Trong cửa hợp lệ, X1 và X2 là hai mã yêu cầu khác nhau, cùng nền 7 và cùng đích 14:15. X1 chốt thành công. Phản hồi X1 bị mất; bản X1 cùng nội dung tới lại. X2 tới sau khi nền đã đổi.

**Yêu cầu:** Lập bảng kết quả cho ba lần nhận, ghi hạn, phiên bản, lượt, lượng giữ cuối; giải thích X2 có thể thấy “đã đạt đích” nhưng không được ghi thêm một chấp thuận như thế nào.

<details>
<summary>Tự đối chiếu bài 1</summary>

X1 lần đầu tạo duy nhất chuyển nền 7 → 8, hạn 14:10 → 14:15 và lượt 0 → 1. X1 truyền lại trả quyết định đó; không tạo thêm chuyển đổi. X2 xung đột nền 7 vì nguồn hiện ở nền 8; phản hồi có thể kèm hạn 14:15 và ghi mục tiêu đã đạt, nhưng X2 không tạo quyết định gia hạn thứ hai. Cuối cùng vẫn hai chiếc, một quyền giữ, nền 8, một lượt đã dùng, hạn 14:15. Cần phân biệt mã lần truyền, mã yêu cầu và lần chuyển quyền để chứng minh kết quả.

| Lần nhận | Kết quả của yêu cầu | Hạn hiện hành | Nền | Lượt đã dùng | Lượng giữ |
| :--- | :--- | :--- | :--- | :--- | :--- |
| X1 lần đầu | Chấp thuận một chuyển đổi | 14:15 | 8 | 1 | 2 |
| X1 truyền lại | Phát lại quyết định gốc | 14:15 | 8 | 1 | 2 |
| X2 nền 7 đến sau | Xung đột nền; mục tiêu đã đạt nhờ X1 | 14:15 | 8 | 1 | 2 |

</details>

### Bài 2. Hạn cũ, hạn mới và công việc dọn cũ

**Dữ kiện:** H-Y bắt đầu 15:00, hạn 15:10. EX-Y chốt lúc 15:09:59, hợp lệ, kéo đến 15:15. Công việc dọn nền cũ chạy 15:10:02. Không có gia hạn tiếp theo hoặc đơn chấp nhận trước 15:15. Một yêu cầu gia hạn mới chỉ chốt được tại đúng 15:15:00. Dùng chính sách của bài.

**Yêu cầu:** Xác định tác động của công việc dọn, hiệu lực tại 15:15, kết quả yêu cầu mới và điều kiện để khách có thể mua tiếp. Không giả định có người khác hay chưa có người khác giữ hàng.

<details>
<summary>Tự đối chiếu bài 2</summary>

Công việc dọn cũ không được thả H-Y theo hạn 15:10 vì đã có gia hạn hiệu lực trước hạn đó. Nó phải kiểm tra nguồn hiện hành; quyền vẫn có thể được kết thúc theo hạn mới. Đến đúng 15:15, theo quy ước `chốt < hạn`, quyền tạm không còn đủ điều kiện gia hạn. Yêu cầu mới bị từ chối gia hạn, không hồi sinh H-Y. Khách chỉ tiếp tục được nếu một quyết định cấp quyền mới thành công dựa trên nguồn, giá, ưu đãi và điều kiện hiện tại; không thể kết luận “chắc chắn còn” chỉ vì chưa thấy người khác.

</details>

### Bài 3. Gia hạn hàng nhưng không gia hạn mọi quyền

**Dữ kiện:** Giỏ có một áo thực trả 240.000 và một bình thực trả 160.000 sau phân bổ ưu đãi, phí 20.000; tổng xác nhận 420.000. Quyền áo đủ đến 16:20. Quyền bình được gia hạn từ 16:10 đến 16:15. Quyền dùng ưu đãi của bản xác nhận chỉ đủ đến 16:12. Khách hoàn tất các thao tác tại 16:13. Cửa hàng chỉ nhận trọn giỏ khi mọi quyền cần thiết còn hiệu lực và phải được khách chấp thuận lại khi giá thay đổi.

**Yêu cầu:** Có được báo giỏ đã giữ đến 16:20 không? Có thể nhận luôn đơn 420.000 không? Nêu cách tiếp tục mà không tự đổi giá hoặc trừ ưu đãi lần hai. Phần tiền nào chưa được phép suy luận?

<details>
<summary>Tự đối chiếu bài 3</summary>

Không thể báo toàn giỏ đến 16:20: bình chỉ đến 16:15, còn ưu đãi là một quyền khác đã hết tại thời điểm quyết định. Không đủ căn cứ nhận đơn 420.000 theo bản cũ chỉ nhờ giữ hàng còn hạn. Cần kiểm tra và lập phương án giá/ưu đãi hiện tại, xác định khả năng giữ nguồn trong quá trình đó và yêu cầu khách xác nhận lại khi cần; không tự nâng tổng hoặc tự giữ thêm hạn. Dữ kiện không cho giá thay thế, điều kiện cấp lại mã hoặc kết quả giao dịch tiền, nên không được bịa tổng mới, số đã thu hay nghĩa vụ hoàn. Nếu đã có tiền thật, phải đối chiếu riêng trước khi quyết định cách xử lý.

</details>

### Bài 4. Bàn giao kết quả cạnh tranh và hoàn một phần

**Dữ kiện:** H-Z giữ bình cuối từ 17:00, sau một gia hạn hợp lệ đang ở nền 9, hạn 17:15, đã dùng một lượt. Tại 17:13 khách xin lần hai đến 17:20. Song song, một bản công việc hết hạn lập từ nền 8/hạn 17:10 được chuyển tới. Lần hai được chấp thuận trước khi các thao tác nhận đơn chốt. Đơn O-Z được chấp nhận 17:19:59, gồm hai áo 250.000/chiếc và bình 200.000; giảm 70.000 phân bổ 50.000 cho áo, 20.000 cho bình; phí 25.000. Thu thành công đúng một khoản bằng tổng đơn. Sau giao đủ, khách trả một áo; không xét lại giảm và không hoàn phí. Kết quả hoàn thành công bị gửi lặp.

**Yêu cầu:** Lập bảng nền/hạn/lượt trước khi nhận đơn, giải thích tác động bản hết hạn cũ và sự kiện hết hạn 17:20, tính tổng thu–hoàn–ròng, rồi viết ba tiêu chí kiểm tra chống lặp, chuyển quyền và tiền.

<details>
<summary>Tự đối chiếu bài 4</summary>

Lần hai chuyển nền 9 → 10, hạn 17:15 → 17:20, lượt 1 → 2; lượng bình vẫn một. Công việc nền 8/hạn 17:10 không có quyền thả nền 10. Quyết định chấp nhận 17:19:59 chuyển quyền bình sang đơn, nên sự kiện hết hạn checkout 17:20 không giải phóng hàng của O-Z.

| Mốc đã xác minh | Nền giữ tạm | Hạn giữ tạm | Lượt đã dùng | Phần bình được bảo vệ |
| :--- | :--- | :--- | :--- | :--- |
| Trước lần xin thứ hai | 9 | 17:15 | 1 | Một chiếc của H-Z |
| Lần thứ hai chốt hợp lệ | 10 | 17:20 | 2 | Vẫn một chiếc của H-Z |
| Công việc nền 8 tới sau | 10, không đổi | 17:20, không đổi | 2 | Không bị thả theo công việc cũ |
| Chấp nhận lúc 17:19:59 | Ghi chuyển quyền trên nền 10; lưu phiên bản kết quả | Hạn checkout không còn là căn cứ thả phần đã chuyển | 2, lưu lịch sử | Một chiếc phục vụ O-Z |

Tiền hàng trước giảm là 700.000; sau giảm là 630.000; cộng phí 25.000 thành 655.000 đã thu. Hai áo thực trả tổng 450.000, mỗi áo 225.000; bình 180.000. Hoàn một áo 225.000 một lần. Thu ròng 430.000 bằng áo giữ 225.000 + bình 180.000 + phí 25.000. Thông báo hoàn lặp không tăng tổng hoàn.

Ba tiêu chí mẫu:

1. Cho trước lần hai đã chốt, khi gửi lại chính yêu cầu hoặc nhận tác vụ nền cũ, thì hạn/lượt vẫn 17:20 và 2, lượng bình không tăng/giảm do các bản trùng.
2. Cho trước O-Z đã được chấp nhận với quyền bình, khi hết hạn checkout tới, thì bình vẫn được bảo vệ cho O-Z và liên kết chuyển quyền được truy ra.
3. Cho trước một nghĩa vụ hoàn áo 225.000 đã thành công, khi nhận lại kết quả cùng giao dịch, thì tổng hoàn vẫn 225.000, thu ròng vẫn 430.000; gia hạn không làm thay phân bổ giảm gốc.

</details>

## Câu hỏi tự kiểm tra

1. Mã yêu cầu và phiên bản nền bảo vệ hai điều khác nhau nào trong một lần gia hạn?
2. Vì sao hai mã khác nhau cùng đề nghị 09:15 không đủ căn cứ ghi hai chấp thuận, dù hạn cuối vẫn là 09:15?
3. Công việc dọn chưa chạy sau hạn có chứng minh quyền tạm còn hiệu lực không? Nguồn nào phải quyết định?
4. Một phản hồi gia hạn thành công cũ tới sau khi đơn hình thành nên được trình bày ra sao?
5. Vì sao còn giữ hàng không chứng minh mã giảm hoặc quyền thu vẫn còn hiệu lực?
6. Hạn đích bằng hạn hiện tại có luôn được trả “không đổi” không, và số lượt phải xử lý thế nào?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Mã yêu cầu nhận diện cùng một ý định qua nhiều lần truyền; nền ràng buộc điều kiện của trạng thái mà ý định dựa vào. Chỉ có mã không chặn được hai yêu cầu mới cùng sửa một nền; chỉ có nền không đủ tra lại quyết định của một yêu cầu mất phản hồi.
2. Chúng đang cạnh tranh cho cùng cơ hội chuyển đổi từ một nền. Ghi hai chấp thuận có thể tiêu hai lượt, làm sai nhật ký hoặc quyền xin tiếp dù hạn nhìn giống nhau; phải giữ một quyết định thắng và kết quả xung đột nền của yêu cầu còn lại.
3. Không. Việc dọn là tác động xử lý, còn hiệu lực tuân theo thời điểm và hạn có thẩm quyền. Phải kiểm tra trạng thái, phiên bản và hạn hiện hành tại điểm chốt, không dựa vào đồng hồ máy khách hoặc việc một hàng dữ liệu chưa bị xóa.
4. Giữ nguyên quyết định gốc để truy vết và tách phần hiện tại cho biết quyền đã chuyển cho đơn. Không chạy lại đồng hồ checkout hoặc phát lại lời mời đặt hàng như thể đơn chưa có, vì thông báo tới muộn không đổi sự thật mới đã xác minh.
5. Hàng, ưu đãi, báo giá và quyền thu có đối tượng, điều kiện và thời hạn riêng. Muốn nhận giỏ phải kiểm tra mọi quyền bắt buộc theo hợp đồng; kéo dài một quyền không tạo bằng chứng kéo dài quyền khác.
6. Không luôn. Theo chính sách ca, phải có đúng nền và phạm vi hợp lệ; nền cũ nhận xung đột trước, không dùng hạn trùng để che thay đổi. Với yêu cầu không đổi hợp lệ, hạn và phiên bản không đổi, số lượt không tăng vì không có quyết định kéo dài thực tế.

</details>

## Checklist nghiệm thu

- [ ] Mỗi đề nghị xác định được chủ thể, lần mua, mã giữ, lượng, nguồn, nền và hạn đích bất biến.
- [ ] Hợp đồng nêu rõ cửa xin thêm, quy ước đúng tại hạn, nguồn thời gian và cách xử lý kết quả chưa rõ.
- [ ] Trần tuổi dùng thời điểm bắt đầu bất biến; đổi thiết bị hoặc gửi lại không đặt lại tuổi hay số lượt.
- [ ] Gửi lại cùng mã và cùng nội dung trả quyết định cũ hoặc trạng thái đang xử lý, không tăng hạn, lượt hoặc lượng.
- [ ] Cùng mã nhưng đổi hạn đích bị nhận diện xung đột; dữ kiện gốc không bị ghi đè.
- [ ] Hai yêu cầu khác mã cùng nền có đúng một chuyển đổi thắng; yêu cầu thua không tự đổi nền rồi xin thêm.
- [ ] Công việc hết hạn nền cũ không giải phóng quyền đã gia hạn; quyền vẫn kết thúc được theo hạn hiện hành.
- [ ] Sau chấp nhận đơn, hết hạn hoặc gia hạn checkout không thả hàng cam kết, đổi lịch đơn hay tạo lần giữ thứ hai.
- [ ] Kết quả nhiều quyền giữ chỉ rõ từng phạm vi; một phần thành công không biến thành lời hứa toàn giỏ.
- [ ] Gia hạn không tự đổi giá, phí, quyền ưu đãi hoặc giao dịch tiền; tiền hoàn từng phần dùng căn cứ đã chốt.
- [ ] Ca tiền đến sau khi hàng thuộc khách khác đi vào đối chiếu/bù riêng; không hồi sinh quyền cũ hoặc hoàn hai lần.
- [ ] Nhật ký giải thích được quyết định trước/sau và phản hồi hiện tại theo đúng quyền xem; đủ ca biên, không chứa dữ liệu thanh toán bí mật.

## 12. Cách chốt đặc tả để vận hành dùng được

Một đặc tả gia hạn hoàn chỉnh nên bàn giao được ba lớp, không chỉ một màn hình có đồng hồ:

- **Hợp đồng chính sách:** quyền nào được xin, cửa thời gian, trần tuổi, số lượt, chủ thể, điều kiện ngoại lệ và những quyền không tự được kéo dài.
- **Hợp đồng quyết định:** danh tính yêu cầu, nền bất biến, hạn đích, kết quả gửi lại/xung đột, điểm xét hiệu lực, sự cạnh tranh với hết hạn và chuyển quyền cho đơn.
- **Hợp đồng bằng chứng:** hạn và phiên bản trước/sau, lịch sử quyết định, liên kết tiền–đơn, thông tin hiện tại tách khỏi kết quả gốc, và cách vận hành đối chiếu khi phản hồi chưa rõ.

Giữ thêm thời gian chỉ có ý nghĩa khi vẫn biết chính xác đang giữ cái gì, cho ai và đến đâu. Thiết kế tốt không biến một bấm thành nhiều đặc quyền, không dùng một phản hồi mất để tạo lại hàng hoặc tiền, và không để công việc hết hạn cũ xóa một cam kết mới đã hợp lệ.

## Tài liệu tham khảo

1. [commercetools — Carts API](https://docs.commercetools.com/api/projects/carts): Tra **Set Reservation Expiration in Minutes**, `ReserveOnCart` và cảnh báo khi một quyền giữ không đổi hạn được để đối chiếu kết quả từng phần. Các mức mười/hai mươi phút của bài là chính sách ca, không suy từ giới hạn nền tảng.
2. [Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra nhận diện lần gửi lại, so khớp tham số và kết quả đã lưu theo phiên API; dùng để phân biệt chống lặp truyền thông với quyền xin thêm thời gian, không coi thời hạn lưu khóa của nhà cung cấp là tuổi giữ hàng.
3. [IETF — RFC 9110, mục 13.1.1 If-Match](https://www.rfc-editor.org/rfc/rfc9110.html#name-if-match): Tra điều kiện trên phiên bản biểu diễn nhằm tránh cập nhật đè từ nền cũ; đây là tham chiếu kỹ thuật cho điều kiện cạnh tranh, không thay chính sách phân xử hay tính nguyên vẹn của toàn luồng hàng–đơn–tiền.
