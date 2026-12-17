# Phê duyệt chuyển hoàn và xử lý yêu cầu giữ hàng để giao tiếp

> **Trọng tâm bài học:** Phê duyệt chuyển hoàn và chấp thuận giữ hàng là hai quyết định phải gắn với đúng kiện, quyền chỉ dẫn và khả năng kiểm soát hàng thực tế. **Nguyên tắc cốt lõi:** Chỉ một chỉ dẫn thực thi được có hiệu lực tại điểm chốt; dùng nhật ký quét, chứng từ bàn giao và sổ COD để kiểm chứng, không lấy nhãn trạng thái thay cho bằng chứng.

## Mục tiêu học tập

- Phân biệt phạm vi đơn hàng, kiện hàng, vận đơn và lần giao khi quyết định giữ hoặc hoàn.
- Xác định thẩm quyền, thời hạn giữ và bằng chứng cần có trước khi chấp thuận yêu cầu.
- Lập quy tắc chuyển trạng thái ngăn giữ hàng và bàn giao hoàn cùng thành công trên dữ liệu cũ.
- Đối chiếu nhật ký quét và bảng kê COD để xử lý giao một phần, quét trùng, mất kết nối và sự kiện sai thứ tự.
- Viết tiêu chí nghiệm thu đo được cho thu hồi duyệt hoàn, hết hạn giữ và xử lý chênh lệch tiền.

## Bối cảnh nghiệp vụ và kết quả cần đạt

Một kiện giao chưa thành công không đồng nghĩa với việc kiện đó đã được phép trả về người gửi. Giữa lần giao thất bại và chuyến xe hoàn thường còn các quyết định: có giao thêm không, ai được yêu cầu giữ hàng, giữ đến bao giờ, ai chịu phí và thời điểm nào một yêu cầu mới không còn được chấp nhận theo luồng thông thường.

Bài học tập trung vào việc phân tích các quyết định đó trong vận hành logistics: thiết kế quy tắc phê duyệt chuyển hoàn, xử lý yêu cầu giữ để giao tiếp và đối chiếu quyết định với vị trí thực tế của hàng. Phạm vi là hàng hóa thông thường, được phép vận chuyển, trong quy trình được các bên có thẩm quyền chấp thuận. Các trạng thái, vai trò và thời hạn dưới đây là mô hình minh họa để phân tích; khi triển khai phải đối chiếu chính sách dịch vụ và thỏa thuận vận chuyển thực tế, không coi chúng là một quy định chung cho mọi đơn vị.

## 1. Xác định đúng đối tượng của quyết định

### 1.1. Không dùng “đơn hàng” để thay cho mọi đối tượng

| Đối tượng | Ý nghĩa trong bài | Ví dụ tác động của yêu cầu giữ hoặc hoàn |
|---|---|---|
| Đơn hàng | Cam kết thương mại gồm một hoặc nhiều mặt hàng | Một đơn có thể đã giao được một phần; không được biến toàn bộ đơn thành “chưa giao” chỉ vì phần còn lại cần hoàn |
| Kiện hàng | Đơn vị vật lý được đóng gói, quét mã, lưu giữ và bàn giao | Kiện A đã giao, kiện B đang ở kho: quyết định giữ hoặc hoàn phải chỉ rõ kiện B |
| Vận đơn | Hồ sơ vận chuyển và các điều kiện dịch vụ liên quan | Một vận đơn có thể liên kết nhiều kiện nếu mô hình của đơn vị cho phép; không được mặc định quan hệ một-một |
| Lần giao | Một lần thực hiện nhiệm vụ giao cụ thể | Lần giao thứ hai thất bại không tự tạo quyền chuyển hoàn nếu điều kiện chuyển hoàn chưa thỏa |
| Yêu cầu nghiệp vụ | Đề nghị giữ hàng, giao lại hoặc chuyển hoàn, có người yêu cầu và phạm vi | Một cuộc gọi được ghi nhận chưa phải là lệnh điều phối có hiệu lực |
| Quyết định phê duyệt | Kết quả xét một yêu cầu hoặc quy tắc tự động đã được ủy quyền | “Đã duyệt hoàn” cho phép chuẩn bị hoàn, chưa chứng minh hàng đã rời kho |
| Chuyến/bảng kê bàn giao hoàn | Tập hàng được dự kiến hoặc xác nhận đưa sang luồng hoàn | Đưa kiện vào bảng kê nháp khác với việc hai bên xác nhận bàn giao thực tế |

Ví dụ minh họa: đơn DH-208 có hai kiện K-208A và K-208B. K-208A đã giao có bằng chứng giao hàng hợp lệ; K-208B giao không thành công và đã về bưu cục. Người gửi yêu cầu giữ K-208B để giao vào một ngày khác. Hệ thống phải giữ nguyên kết quả của K-208A, tạo yêu cầu theo phạm vi K-208B và chỉ tổng hợp đơn ở mức “đã giao một phần, phần còn lại đang xử lý”. Nếu giao diện chỉ có một nút “giữ đơn”, BA phải làm rõ nút đó áp dụng cho những kiện nào trước khi chốt yêu cầu.

### 1.2. Tách ba trục thông tin

Một trạng thái duy nhất như `CHO_HOAN` thường không đủ để điều hành. Nên phân biệt ít nhất ba trục sau:

| Trục | Câu hỏi cần trả lời | Giá trị minh họa |
|---|---|---|
| Quyết định | Đã cho phép làm gì với kiện? | Chưa quyết định; chờ duyệt hoàn; đang giữ có hạn; đã duyệt hoàn; cho phép giao lại |
| Vận hành vật lý | Kiện hiện ở đâu, do ai giữ, đã bàn giao chưa? | Đang ở nhân viên giao; đang nhận về kho; tại vị trí lưu; đã bàn giao hoàn; đang trung chuyển hoàn |
| Tiền và chứng từ | Tiền thu, phải thu, phải nộp và chứng từ đã khớp chưa? | Chưa phát sinh thu; đã thu chờ nộp; đã đối soát; có chênh lệch chờ xử lý |

Ba trục có liên hệ nhưng không thay thế nhau. “Đang giữ” không chứng minh kho đã nhận lại kiện; “đã duyệt hoàn” không xóa khoản tiền nhân viên đã thu; “đã thu COD” không tự chứng minh giao hàng thành công khi bằng chứng giao hàng còn thiếu hoặc đang tranh chấp.

## 2. Chuỗi quyết định từ giao thất bại đến bàn giao hoàn

### 2.1. Luồng nghiệp vụ nền

```mermaid
flowchart TD
    A["Ghi nhận lần giao không thành công"] --> B["Kiểm tra lý do, bằng chứng và chính sách"]
    B --> C["Xác nhận bên giữ kiện và quyền chỉ dẫn"]
    B -->|Thiếu bằng chứng| K["Mở tra soát và giao người xử lý"]
    K --> B
    C --> D{"Chỉ dẫn nào đủ điều kiện?"}
    D -->|Giữ có hạn| E["Chấp thuận giữ và xác nhận khả năng lưu"]
    E --> F["Có lịch giao hoặc hết hạn giữ"]
    F --> C
    D -->|Giao tiếp| G["Tạo nhiệm vụ với mã lần giao mới"]
    D -->|Chuyển hoàn| H["Phê duyệt chuyển hoàn"]
    H --> I["Chuẩn bị bảng kê hoàn chưa chốt"]
    I --> J["Kiểm tra chỉ dẫn hiện hành và xác nhận bàn giao"]
    J --> L["Khóa luồng giữ thông thường, chuyển trách nhiệm"]
```

Việc nhận hàng về kho có thể diễn ra song song với việc chờ quyết định. Khi kiện vẫn nằm trên tuyến giao, một yêu cầu giữ có thể được ghi nhận để chờ thực hiện, nhưng không được báo “đã giữ tại kho” trước khi có bằng chứng kho nhận kiện.

Không mặc định rằng giao thất bại đủ một số lần cố định là tự động hoàn. Từng dịch vụ cần xác định rõ số lần giao, cách tính một lần giao hợp lệ, lý do cho phép dừng sớm, thời gian lưu và quyền đưa chỉ dẫn tiếp theo. Một bản ghi lỗi ứng dụng hoặc một bản quét lặp không được tính thành một lần giao mới.

### 2.2. Các mốc cần phân biệt

1. **Gửi đề nghị hoàn:** mở hồ sơ xem xét, chưa cấp quyền xuất hàng.
2. **Duyệt hoàn:** người hoặc bộ quy tắc có thẩm quyền đồng ý chuyển hoàn cho phạm vi được duyệt.
3. **Đưa vào kế hoạch hoàn:** bố trí vị trí, chuyến, bảng kê; vẫn phải kiểm tra quyết định còn hiệu lực.
4. **Xác nhận bàn giao hoàn:** ghi nhận bên giao, bên nhận, kiện, thời điểm và chứng từ bàn giao thực tế.
5. **Đang vận chuyển hoàn:** hàng đã vào luồng vận chuyển ngược; yêu cầu giao lại phải theo quy trình ngoại lệ riêng nếu dịch vụ hỗ trợ.
6. **Trả về người gửi thành công:** cần bằng chứng giao trả; không suy từ trạng thái đã duyệt hoặc đã xuất kho.

Mốc đóng luồng thay đổi thông thường phải được quy định rõ. Trong mô hình bài học, mốc đó là **xác nhận bàn giao hoàn thực tế**. Trước mốc này có thể xem xét thu hồi quyết định hoàn và giữ lại kiện nếu vẫn kiểm soát được hàng. Sau mốc này không được dùng nút “giữ tại bưu cục giao” để đảo ngược lịch sử. Nếu có dịch vụ chặn hoàn hoặc chuyển hướng, phải tạo yêu cầu riêng, xác nhận khả năng thực hiện với đơn vị đang giữ hàng và chỉ thông báo kết quả sau khi có xác nhận.

## 3. Hồ sơ và thẩm quyền phê duyệt chuyển hoàn

### 3.1. Hồ sơ đủ để ra quyết định

| Nhóm dữ liệu | Nội dung tối thiểu cần xác minh | Mục đích vận hành |
|---|---|---|
| Phạm vi | Mã vận đơn, mã kiện, phần hàng liên quan, phiên bản hồ sơ | Không duyệt nhầm toàn bộ vận đơn khi chỉ một kiện cần hoàn |
| Lịch sử giao | Mã lần giao, kết quả, lý do, thời điểm phát sinh, bằng chứng liên quan | Kiểm tra điều kiện hoàn và tránh đếm quét trùng như lần giao mới |
| Chỉ dẫn hiện hành | Yêu cầu giữ/giao lại/hoàn còn hiệu lực, người gửi, hiệu lực, phạm vi | Không để lệnh hoàn đi ngược một chỉ dẫn hợp lệ chưa hết hạn |
| Trách nhiệm giữ hàng | Đơn vị, nhân sự/vai trò nhận giữ, vị trí hoặc chặng hiện tại, bằng chứng bàn giao gần nhất | Biết bên nào phải thực hiện quyết định và bên nào cần xác nhận |
| Căn cứ quyền hạn | Danh tính và quyền của bên yêu cầu, vai trò người duyệt, chính sách áp dụng | Không coi người có thể tra cứu là người có quyền đổi hướng hàng |
| Tiền và phí | COD đã thu/chưa thu, khoản đang chờ đối soát, phí hoàn/lưu/giao thêm và bên chịu theo thỏa thuận | Tránh hoàn hàng nhưng làm mất dấu nghĩa vụ tiền và phí |
| Đích hoàn | Điểm nhận hoàn hợp lệ, thông tin liên hệ cần thiết, điều kiện nhận | Tránh duyệt một lệnh không có đích thực thi hợp lệ |
| Ngoại lệ | Chênh lệch số lượng, mất dấu quét, hư hỏng, tranh chấp hoặc dữ liệu đến muộn | Chuyển đúng tuyến xử lý thay vì ép trạng thái cho khớp |

Bằng chứng có thể là nhật ký quét, kết quả liên hệ, bằng chứng giao hàng, biên bản bàn giao hoặc bảng kê COD. Chỉ thu thập phần cần thiết cho quyết định; quyền xem số điện thoại, địa chỉ, hình ảnh và chứng từ phải phù hợp nhiệm vụ. Không yêu cầu ảnh hay chữ ký giả để “đủ hồ sơ”. Thiếu bằng chứng phải được thể hiện là thiếu, kèm người chịu trách nhiệm bổ sung hoặc thẩm quyền xử lý ngoại lệ.

### 3.2. Ma trận vai trò minh họa

| Vai trò | Được làm | Không được mặc định có quyền |
|---|---|---|
| Nhân viên giao | Ghi nhận lần giao, bằng chứng, lý do không giao được; đề xuất xử lý | Tự duyệt hoàn do mình đề xuất hoặc tự xác nhận thay kho đã nhận kiện |
| Chăm sóc khách hàng | Tiếp nhận yêu cầu, xác minh nguồn yêu cầu, thông báo kết quả | Cam kết đã giữ hoặc đã chặn hoàn khi vận hành chưa xác nhận |
| Điều phối/bưu cục giữ hàng | Xác nhận hàng đang kiểm soát được, đề xuất thời gian giữ, tổ chức giao tiếp | Thay đổi quyền chỉ dẫn đã được hợp đồng phân cho bên khác |
| Người duyệt có thẩm quyền | Duyệt/từ chối hoàn hoặc ngoại lệ giữ trong hạn mức được giao | Duyệt vượt phạm vi địa bàn, dịch vụ, loại phí hoặc mức ngoại lệ |
| Nhân viên kho | Nhận, định vị, quét, bàn giao kiện theo quyết định còn hiệu lực | Suy quyền hoàn chỉ từ việc kiện đã nằm trong khu vực hàng hoàn |
| Bộ phận đối soát | Xác định số phải thu, số đã thu/nộp và chênh lệch | Sửa kết quả giao thực tế để làm cho bảng kê tiền hết lệch |

Quyền chỉ dẫn của người gửi và người nhận phải lấy từ thỏa thuận dịch vụ, không tự suy rằng ai gọi trước thì được ưu tiên. Ví dụ, người nhận có thể được đổi khung giờ nhưng không được tự quyết định địa chỉ hoàn về người gửi. Nếu người gửi yêu cầu hoàn trong lúc người nhận xin giao lại, phải có quy tắc giải quyết xung đột theo thẩm quyền và phạm vi; không chỉ so sánh thời điểm gửi tin nhắn.

Một số trường hợp có thể duyệt tự động, nhưng phải là chính sách được phê chuẩn: điều kiện đầu vào, phạm vi dịch vụ, phiên bản quy tắc, ngoại lệ loại trừ và người chịu trách nhiệm phải truy vết được. Hết thời gian chờ duyệt không có nghĩa là mặc nhiên được duyệt.

### 3.3. Điều kiện duyệt và kết quả từ chối

Một quyết định hoàn thông thường chỉ có hiệu lực khi đồng thời đáp ứng các điều kiện đã chọn cho dịch vụ:

- Đúng kiện, đúng chủ thể có quyền yêu cầu; căn cứ hoàn và đích hoàn hợp lệ.
- Bằng chứng giao và chỉ dẫn hiện hành đã được kiểm tra; không có yêu cầu giữ được chấp nhận còn hiệu lực mâu thuẫn với lệnh hoàn.
- Vị trí và bên chịu trách nhiệm đủ rõ để thực hiện bước tiếp theo. Nếu chưa xác định được kiện thì mở tra soát, không dùng “đã hoàn” để đóng hồ sơ.
- Các kiện đã giao và phần tiền đã thu được tách khỏi phạm vi hoàn.
- Người duyệt có quyền tại thời điểm duyệt; những điều kiện cần người thứ hai hoặc cấp cao hơn đã hoàn tất.

Kết quả không chỉ có “duyệt” và “từ chối”. Có thể cần “chờ bổ sung bằng chứng” hoặc “chờ giải quyết xung đột”. Với mỗi kết quả, cần trả mã lý do, người/nhóm tiếp theo, hạn xử lý và việc nào bị chặn. Một yêu cầu bị từ chối không tự động biến thành lệnh giao tiếp; tuyến giao tiếp cũng phải thỏa điều kiện riêng.

## 4. Giữ hàng để giao tiếp là một cam kết vận hành có hạn

### 4.1. Phân biệt tiếp nhận với chấp thuận

Yêu cầu “giữ lại giúp tôi” có ít nhất ba mức khác nhau:

- **Đã tiếp nhận:** có mã yêu cầu, nhưng đang xác minh quyền hoặc khả năng thực hiện.
- **Đã chấp thuận giữ:** đã kiểm tra điều kiện, xác nhận thời hạn và chặn luồng hoàn theo phạm vi hợp lệ.
- **Đã bố trí lưu giữ thực tế:** đơn vị đang giữ kiện xác nhận vị trí và trách nhiệm lưu giữ.

Ba mức không nhất thiết là ba trạng thái giao diện riêng, nhưng dữ liệu và thông báo phải phân biệt được. Nếu kiện đang trên xe và chưa được kho nhận, chỉ có thể thông báo “đã nhận yêu cầu giữ, chờ xác nhận tiếp nhận hàng”, không được khẳng định đang lưu an toàn tại một kệ cụ thể.

Một bản ghi giữ hàng cần có:

| Trường | Quy tắc cần làm rõ |
|---|---|
| `hold_request_id` | Duy nhất cho một yêu cầu; yêu cầu gia hạn phải liên kết yêu cầu gốc |
| Phạm vi kiện | Liệt kê kiện được giữ, không chọn nhầm kiện đã giao hoặc đang hoàn ở chặng khác |
| Người yêu cầu và căn cứ quyền | Đã xác minh qua kênh nào; quyền đó có bao gồm giữ và giao thêm không |
| Thời điểm có hiệu lực | Không được sớm hơn thời điểm quyết định thực sự được chấp thuận bằng cách sửa ngược lịch sử |
| Thời điểm hết hạn | Mốc cụ thể, múi giờ, cách xử lý ngày nghỉ hoặc thời gian ngừng phục vụ nếu có |
| Đơn vị chịu trách nhiệm | Ai giữ hàng, ai theo dõi hạn, ai xác nhận đã loại khỏi kế hoạch hoàn |
| Điều kiện giao tiếp | Ngày/khung dự kiến, địa chỉ theo phạm vi được phép, khả năng tuyến giao, COD còn phải thu |
| Chi phí và bên chịu | Chỉ áp dụng theo thỏa thuận đã xác nhận; không tự hứa miễn phí hoặc phát sinh phí |
| Kết quả khi hết hạn | Đánh giá lại, yêu cầu chỉ dẫn mới hoặc chuyển đề nghị hoàn theo chính sách đã duyệt |

### 4.2. Khi nào nên chấp thuận hoặc không chấp thuận?

Chấp thuận giữ cần khả thi cả về quyền lẫn vận hành. Kiện còn ở điểm có thể kiểm soát, chưa qua mốc đóng luồng thông thường, có khả năng lưu giữ phù hợp và thời hạn nằm trong giới hạn dịch vụ. Yêu cầu “giữ vô thời hạn” không tạo ra một cam kết thực thi được.

Nếu kiện đã được duyệt hoàn nhưng chưa bàn giao, có thể nhận yêu cầu giữ để xem xét. Tuy nhiên, chỉ được báo chấp thuận sau khi thu hồi hoặc thay thế hợp lệ quyết định hoàn, loại kiện khỏi bảng kê chưa chốt và xác nhận hàng không bị chất nhầm lên chuyến hoàn. Không để hai quyết định “đang giữ” và “được phép bàn giao hoàn” cùng có hiệu lực cho một kiện.

Nếu đã bàn giao hoàn, phải từ chối luồng giữ thông thường với lý do rõ ràng. Có thể tiếp nhận một yêu cầu chặn hoàn riêng khi dịch vụ cho phép, nhưng không bảo đảm thành công trước khi đơn vị đang quản lý chặng hoàn xác nhận. Việc cho phép chặn hoàn không có nghĩa là được bỏ qua trách nhiệm bàn giao hay tự ý thay đổi hàng của một bên khác.

### 4.3. Hết hạn và gia hạn

Khi hết hạn giữ, hệ thống phải đóng hiệu lực giữ và kích hoạt hành động đã được phê chuẩn. Cần phân biệt:

- Hết hạn giữ nhưng còn đủ điều kiện giao tiếp: điều phối xem xét hoặc tạo nhiệm vụ theo quy tắc đã ủy quyền.
- Hết hạn giữ và đủ điều kiện đề nghị hoàn: tạo đề nghị hoặc duyệt tự động nếu đã có chính sách tự động tương ứng.
- Hết hạn giữ nhưng còn tranh chấp, mất dấu kiện hoặc dữ liệu chưa xác minh: mở ngoại lệ, chỉ định bên xử lý; không ép hoàn để hết danh sách tồn.

Gia hạn là một quyết định có lịch sử riêng: hạn cũ, hạn mới, lý do và người duyệt. Yêu cầu gia hạn chưa được duyệt không tự kéo dài hạn. Tác vụ hết hạn phải kiểm tra phiên bản hiện tại, tránh đóng một lệnh giữ đã được gia hạn hợp lệ hoặc tạo thêm nhiều yêu cầu hoàn khi chạy lại.

## 5. Bảng chuyển trạng thái và cơ chế chống quyết định mâu thuẫn

### 5.1. Quy tắc chuyển trạng thái minh họa

Bảng này mô tả trục quyết định, không thay cho nhật ký vị trí vật lý hoặc sổ tiền. Mỗi chuyển đổi phải ghi lịch sử, lý do, người thực hiện và phiên bản trước/sau.

| Trạng thái quyết định hiện tại | Sự kiện/yêu cầu | Điều kiện chính | Kết quả |
|---|---|---|---|
| Chưa quyết định | Đề nghị chuyển hoàn | Căn cứ hoàn hợp lệ, phạm vi rõ | Chờ duyệt hoàn |
| Chờ duyệt hoàn | Người có quyền duyệt | Đủ hồ sơ; không có xung đột chưa giải quyết | Đã duyệt hoàn |
| Chờ duyệt hoàn | Chấp thuận giữ | Quyền và khả năng giữ hợp lệ | Đang giữ; đóng/thay thế đề nghị hoàn với lý do |
| Đã duyệt hoàn | Xin giữ | Chưa bàn giao thực tế; được phép thu hồi; kho xác nhận | Đang giữ sau khi thu hồi quyết định và gỡ khỏi kế hoạch hoàn |
| Đang giữ | Chấp thuận giao tiếp | Còn hiệu lực hoặc có quyết định mới hợp lệ; hàng sẵn sàng | Cho phép giao tiếp; kết thúc giữ theo mốc dịch vụ quy định, chưa tự chuyển trách nhiệm chỉ vì tạo lịch |
| Đang giữ | Đề nghị hoàn trái với lệnh giữ | Không có quyết định hủy giữ hợp lệ | Không chuyển; chuyển xử lý xung đột |
| Đang giữ | Hết hạn | Kiểm tra phiên bản và chính sách hết hạn | Đóng giữ; tạo bước đánh giá/đề nghị tiếp theo, không mặc nhiên đã hoàn |
| Đã duyệt hoàn | Xác nhận bàn giao hoàn | Quyết định còn hiệu lực; đúng kiện, bên nhận và bảng kê | Khóa luồng giữ thông thường; ghi sự kiện vật lý đã bàn giao |
| Đã bàn giao hoàn về mặt vận hành | Xin giữ/giao tiếp tại bưu cục giao | Đã qua mốc đóng luồng thông thường | Không đảo trạng thái; tiếp nhận ngoại lệ riêng nếu được hỗ trợ |
| Đã giao thành công | Xin giữ hoặc hoàn phần đã giao | Không còn kiện tại mạng lưới theo hồ sơ hợp lệ | Từ chối luồng này; hướng sang quy trình trả hàng sau giao nếu thuộc dịch vụ |

Ở dòng chuyển từ đã duyệt hoàn sang đang giữ, nếu chưa gỡ được kiện khỏi chuyến hoặc chưa xác nhận được hàng thì yêu cầu vẫn ở trạng thái chờ xử lý. Không hoàn tất nửa chừng bằng cách đổi nhãn trên màn hình rồi để kho tự tìm sau.

### 5.2. Xử lý hai lệnh đến gần nhau

Ví dụ, bộ phận chăm sóc khách hàng chấp thuận giữ trong khi kho đang xác nhận bàn giao hoàn. BA cần một quy tắc nhất quán tại điểm chốt:

```text
Khi chốt bàn giao hoàn:
  kiểm tra đúng mã kiện và bên đang chịu trách nhiệm
  kiểm tra phiên bản quyết định chưa thay đổi
  kiểm tra còn quyết định hoàn có hiệu lực
  kiểm tra không có lệnh giữ được chấp thuận đang hiệu lực
  kiểm tra bằng chứng bàn giao và phạm vi bảng kê
  nếu tất cả hợp lệ: ghi bàn giao + khóa luồng thay đổi thông thường
  nếu không: không chốt; trả lý do và yêu cầu đối chiếu
```

Chiều ngược lại, việc chấp thuận giữ cũng phải kiểm tra chưa có bàn giao hoàn hợp lệ. Hai thao tác không được cùng thành công trên một phiên bản cũ. Đây là yêu cầu nghiệp vụ về tính nhất quán; đội phát triển có thể thực hiện bằng kiểm tra phiên bản hoặc cơ chế tương đương. BA cần chỉ rõ kết quả mong đợi, không chỉ ghi chung “không cho xung đột”.

Cần phân biệt **đã được chấp thuận giữ** với **mới gửi yêu cầu giữ**. Nếu chính sách muốn tạm khóa bàn giao ngay khi tiếp nhận một yêu cầu đủ tin cậy, phải quy định rõ quyền tạo khóa, thời hạn xác minh và cách hết hạn khóa. Không để một yêu cầu chưa xác minh vô tình khóa hàng vô thời hạn.

## 6. Nhật ký quét, dữ liệu đến muộn và tiền COD

### 6.1. Nhật ký sự kiện phục vụ quyết định

Để xác định một kiện có còn giữ được hay không, chỉ nhìn “trạng thái mới nhất” là chưa đủ. Nhật ký nên giúp truy được:

- Mã sự kiện, loại sự kiện, mã kiện/vận đơn, mã lần giao hoặc lần bàn giao liên quan.
- Thời điểm phát sinh và thời điểm hệ thống nhận; múi giờ hoặc chuẩn thời gian thống nhất.
- Đơn vị, thiết bị/người thao tác được xác thực; bên giao, bên nhận nếu là bàn giao.
- Vị trí nghiệp vụ, bằng chứng, mã yêu cầu/quyết định làm căn cứ, phiên bản dữ liệu.
- Liên kết sự kiện được sửa hoặc thay thế; lý do và người phê chuẩn điều chỉnh.

Các dấu thời gian là bằng chứng hỗ trợ, không phải chân lý duy nhất. Đồng hồ thiết bị có thể lệch; một bản ghi có thời điểm phát sinh sớm hơn không tự có quyền ghi đè quyết định đã có chứng cứ đối lập. Sự kiện điều chỉnh phải giữ được dấu vết bản gốc, không xóa lịch sử để tạo cảm giác mọi việc diễn ra đúng thứ tự.

### 6.2. Quét trùng không tạo thêm quyền hoặc lần giao

- Cùng `event_id` được gửi lại do mất mạng: xử lý một lần về tác động nghiệp vụ; phản hồi lại kết quả cũ để ứng dụng dừng gửi lại.
- Hai `event_id` khác nhau nhưng cùng mô tả một lần bàn giao: phát hiện khả năng trùng theo mã bàn giao, kiện, bước nghiệp vụ và bằng chứng; không lập hai lần bàn giao hay hai khoản phí.
- Một kiện được quét tại hai bước khác nhau: không loại bỏ chỉ vì mã kiện giống nhau. Quét nhận kho và quét đưa lên tuyến là hai sự kiện khác nhau.

Tiêu chí không phải là “bỏ mọi bản ghi giống nhau”, mà là “một hành động thực tế không bị tính hai lần, những hành động khác nhau vẫn được lưu đúng”.

### 6.3. Mất kết nối và cập nhật sai thứ tự

Giả sử nhân viên giao có bằng chứng đã giao lúc 14:10 nhưng thiết bị chỉ gửi được dữ liệu lúc 14:35. Trong khi đó, lúc 14:20 chăm sóc khách hàng tiếp nhận yêu cầu giữ dựa trên thông tin cũ. Hệ thống không được tự suy rằng hàng vẫn ở kho chỉ vì yêu cầu giữ đến máy chủ trước.

Cần đối chiếu mã lần giao, bằng chứng giao hàng, thời điểm thực tế, người chịu trách nhiệm và bản ghi bàn giao gần nhất. Trong lúc chưa xác minh, đánh dấu xung đột, chặn những bước xuất tiếp hoặc chuyển hướng mâu thuẫn và giao người xử lý. Nếu giao hàng được xác nhận hợp lệ, ghi nhận kết quả giao cùng việc yêu cầu giữ không còn khả năng thực hiện; không xóa yêu cầu giữ để che việc thông báo dựa trên dữ liệu cũ.

Tại điểm chốt bàn giao hoàn, nếu thiết bị không có kết nối để xác minh quyết định hiện tại, luồng trực tuyến không được tự báo chốt thành công. Quy trình ngoại tuyến, nếu được phép, phải có thẩm quyền, bộ chứng từ, cách cấp số duy nhất, phạm vi hiệu lực và bước đối chiếu khi kết nối lại. Một sự kiện bàn giao thực tế đã xảy ra vẫn phải được ghi nhận trung thực; nếu trái chỉ dẫn, mở sự cố vận hành thay vì xóa sự kiện để khớp trạng thái mong muốn.

### 6.4. Giao một phần và COD không được gộp thành một trạng thái

Ví dụ học tập sau sử dụng một chính sách giả định **cho phép giao một phần và đã phân bổ COD theo kiện**:

| Phạm vi | COD được phân bổ | Kết quả |
|---|---:|---|
| K-208A | 600.000 đồng | Đã giao, bằng chứng hợp lệ, xác nhận thu 600.000 đồng |
| K-208B | 400.000 đồng | Chưa giao, đang xin giữ để giao tiếp |
| Tổng đơn DH-208 | 1.000.000 đồng | Đã giao một phần |

Nếu K-208B sau đó được duyệt hoàn thì:

- Phạm vi hoàn và COD chưa thu liên quan là K-208B với 400.000 đồng. Không ghi thêm một khoản tiền “đã hoàn trả” 400.000 đồng vì khoản này chưa được thu.
- Khoản 600.000 đồng đã thu từ K-208A vẫn phải được nộp và đối soát theo quy trình. Chuyển hoàn K-208B không làm mất nghĩa vụ này.
- Nếu bảng kê nộp tiền chỉ xác nhận 550.000 đồng cho khoản thu K-208A, chênh lệch là 600.000 − 550.000 = 50.000 đồng. Cần hồ sơ chênh lệch riêng, không đổi K-208A thành giao thất bại hoặc giảm số đã thu để bảng kê tự khớp.
- Việc có chênh lệch 50.000 đồng có chặn xuất hoàn K-208B hay không là quy tắc dịch vụ phải nêu rõ. Không mặc định mọi chênh lệch tiền đều cho phép giữ hàng của khách hoặc mọi trường hợp đều được bỏ qua.

Nếu dịch vụ không cho giao một phần hoặc chưa có cách phân bổ COD hợp lệ, không được chia tiền tùy ý theo số kiện. Phải xử lý như ngoại lệ, lấy chỉ dẫn có thẩm quyền trước khi giao thêm, hoàn hoặc điều chỉnh khoản phải thu. Phí giao thêm, phí giữ và phí hoàn cũng là các khoản riêng; không tự trừ vào COD nếu thỏa thuận chưa cho phép.

## 7. Sản phẩm mẫu: yêu cầu giữ đến sau khi duyệt hoàn

Đây là dữ liệu minh họa tự chứa, không phải hồ sơ khách hàng thực. Dịch vụ giả định cho phép người gửi có quyền chỉ dẫn xin giữ, nhưng yêu cầu phải được bưu cục chấp thuận trước bàn giao hoàn. Không có cơ chế mặc nhiên giữ khi mới tiếp nhận yêu cầu.

Vận đơn VD-920 có một kiện K-920, COD 750.000 đồng chưa thu. Kiện đã có hai lần giao không thành công được xác minh theo chính sách của dịch vụ, đã được kho nhận lại. Người có thẩm quyền duyệt hoàn lúc 09:00. Kiện nằm trên bảng kê hoàn nháp BK-47, chưa có xác nhận bàn giao. Lúc 09:08, người gửi đã xác thực yêu cầu giữ đến 16:00 ngày hôm sau để giao lại. Lúc 09:09, kho bắt đầu thao tác chốt BK-47.

### Cách phân tích và xử lý

**Bước 1: ghi nhận phạm vi và quyền.** Yêu cầu áp dụng cho K-920; người gửi có quyền theo giả định. Kết quả tiếp nhận là “đang xem xét”, không phải “đã giữ”.

**Bước 2: kiểm tra hàng và mốc đóng luồng.** Kho phải xác nhận K-920 còn trong phạm vi kiểm soát và chưa bàn giao thực tế. Việc có tên trên BK-47 nháp chưa khóa luồng giữ, nhưng việc kiện đã được đưa đến khu xuất không đủ để kết luận còn giữ được.

**Bước 3: thực hiện một trong hai kết quả nhất quán.**

- Nếu quyết định giữ chốt trước bàn giao: thu hồi hiệu lực duyệt hoàn, gỡ K-920 khỏi BK-47 chưa chốt, xác nhận vị trí lưu và hạn giữ. Thao tác chốt hoàn bằng phiên bản cũ phải bị từ chối. Thông báo giữ được chấp thuận chỉ phát ra sau khi các điều kiện này hoàn thành.
- Nếu bàn giao hoàn đã chốt hợp lệ trước khi giữ được chấp thuận: không chấp thuận giữ thông thường. Giữ lại yêu cầu và lý do không thực hiện, thông báo kiện đã vào luồng hoàn. Chỉ mở yêu cầu chặn hoàn riêng nếu dịch vụ hỗ trợ và người có quyền yêu cầu.

Không chọn kết quả theo việc bản tin nào hiển thị đầu tiên trên màn hình của chăm sóc khách hàng. Cần quyết định đã cam kết, bằng chứng bàn giao và phiên bản được kiểm tra tại điểm chốt. Nếu sau đó phát hiện một bàn giao ngoại tuyến xảy ra trước đó nhưng chưa được gửi lên, mở hồ sơ xung đột để xác định thực tế, cập nhật thông báo và xử lý trách nhiệm; không tự xóa bàn giao hoặc lùi thời gian phê duyệt.

**Bước 4: chuẩn bị giao tiếp nếu đã giữ thành công.** Khi có lịch giao được xác nhận, tạo mã lần giao mới, mang theo COD còn phải thu 750.000 đồng. Việc tạo lịch không biến kết quả lần giao cũ thành thành công; lệnh giữ kết thúc theo mốc đã quy định, còn trách nhiệm giữ hàng chỉ chuyển khi có bàn giao tiếp theo.

### Bộ hồ sơ đầu ra hoàn chỉnh và lý do thiết kế

Để chốt một nhánh có kết quả kiểm chứng được, bổ sung các giả định minh họa sau cho **chính ca K-920**, không cộng với ca DH-208: ngày tiếp nhận là D, mọi giờ theo UTC+7; quyết định giữ chốt thành công trước bàn giao; dịch vụ cho giao lại vào sáng D+1, không phát sinh phí thêm trong ca này. Các mã hồ sơ dưới đây chỉ là mã minh họa nội bộ bài học.

| Mốc | Dữ kiện hoặc quyết định lưu trong hồ sơ | Kết quả vận hành/chứng từ |
|---|---|---|
| D, 09:00 | Quyết định hoàn QH-920, phiên bản 17; K-920 tại kho; COD 750.000 đồng chưa thu | BK-47 vẫn là bản nháp, không có chứng từ bàn giao hoàn |
| D, 09:08 | Yêu cầu GH-920 từ người gửi đã xác thực; xin giữ đến D+1, 16:00 | Chờ xét; chưa gửi thông báo giữ thành công |
| D, 09:09 | Kho xác nhận hàng còn kiểm soát; người có quyền chốt giữ và thu hồi QH-920, phiên bản 18 | K-920 được gỡ khỏi BK-47 nháp; kho ghi vị trí lưu H-02 và chịu trách nhiệm giữ đến bàn giao kế tiếp |
| D, 09:09, sau bước trên | Kho gửi chốt hoàn dựa trên phiên bản 17 | Bị từ chối do quyết định đã thay đổi; không sinh bàn giao hoàn, không chuyển trách nhiệm khỏi kho |
| D+1, 08:00 | Điều phối xác nhận lịch, tạo LG-920-03; bàn giao từ kho cho nhân viên giao được hai bên xác nhận | Kết thúc hiệu lực giữ theo quy tắc của ca; COD còn phải thu vẫn 750.000 đồng; lịch sử hai lần giao cũ giữ nguyên |
| D+1, 10:00 | LG-920-03 giao thành công, bằng chứng giao hàng hợp lệ; xác nhận thu 750.000 đồng | Không còn hàng để giữ/hoàn trong luồng này; khoản thu chuyển sang chờ nộp, không tự đánh dấu đã đối soát |
| D+1, 15:00 | Bảng kê nộp COD BK-COD-920 xác nhận đủ 750.000 đồng, liên kết khoản thu của LG-920-03 | Chênh lệch 0 đồng; đối soát hoàn tất theo thẩm quyền, đóng hồ sơ GH-920 |

Bộ quy tắc của hồ sơ này có thể bàn giao cho vận hành và kiểm thử như sau:

| Mã | Given — Điều kiện trước | When — Hành động | Then — Kết quả phải đạt |
|---|---|---|---|
| SP-01 | K-920 chưa bàn giao, QH-920 còn hiệu lực và kho xác nhận giữ được | Người có quyền chấp thuận GH-920 | Thu hồi hiệu lực QH-920, gỡ kiện khỏi BK-47 nháp, lưu hạn D+1 16:00, vị trí và người giữ; chỉ sau đó mới thông báo chấp thuận |
| SP-02 | GH-920 có hiệu lực ở phiên bản 18 | Chốt hoàn với phiên bản 17 | Từ chối vì chỉ dẫn đã đổi; nhật ký có lý do; không tạo bàn giao hoặc phí hoàn |
| SP-03 | Kho còn giữ K-920, lịch giao tiếp được xác nhận và COD chưa thu | Bàn giao cho LG-920-03 | Ghi bằng chứng chuyển trách nhiệm, kết thúc giữ theo mốc của ca; COD phải thu 750.000 đồng gắn với lần giao mới |
| SP-04 | LG-920-03 đã giao có bằng chứng, thu 750.000 đồng | Đối soát với BK-COD-920 nộp đủ | Ghi chênh lệch 0; chỉ đóng nghĩa vụ sau xác nhận đối soát, không suy từ việc giao thành công |
| SP-05 | Bàn giao hoàn hợp lệ đã chốt trước quyết định giữ | Xét GH-920 theo luồng thông thường | Không chấp thuận giữ tại kho giao; lưu lý do đã qua mốc; chỉ tạo yêu cầu chặn hoàn riêng nếu dịch vụ có hỗ trợ và được yêu cầu hợp lệ |

**Ba điểm lựa chọn thiết kế:** (1) Phạm vi theo K-920 và lần giao mới để không viết lại thất bại cũ thành thành công hoặc đếm thêm do quét lặp. (2) Kiểm tra phiên bản cùng bằng chứng bàn giao tại điểm chốt để thao tác trên màn hình cũ không xuất hàng ngược lệnh giữ. (3) Tách bằng chứng giao, khoản thu và bảng kê nộp để việc giữ/hoàn không xóa nghĩa vụ COD và chỉ đóng khi đã đối soát đủ.

**Nhánh ngoại lệ:** SP-05 là kết quả đối nghịch hợp lệ với nhánh mẫu, không thực hiện đồng thời cả hai. Nếu bản ghi bàn giao ngoại tuyến đến muộn làm nghi ngờ thứ tự, không chọn SP-01 chỉ vì đã hiện thông báo: mở hồ sơ xung đột, xác minh bên đang giữ và chứng cứ như mục 6.3; mọi điều chỉnh có lịch sử, không xóa sự kiện. Nếu lần giao mới thất bại hoặc hạn D+1 16:00 đến trước khi có bàn giao giao tiếp, quay lại chính sách hết hạn ở mục 4.3, không tự coi đã giao hay đã hoàn.

## 8. Chuyển phân tích thành yêu cầu và tiêu chí nghiệm thu

### 8.1. Những câu hỏi cần chốt với các bên vận hành

BA nên đi qua từng điểm bàn giao thay vì chỉ hỏi “có cần nút phê duyệt không?”:

1. Điều kiện nào cho phép đề nghị hoàn? Lần giao hợp lệ được nhận diện bằng gì? Ai được xử lý trường hợp dừng giao sớm?
2. Ai được yêu cầu giữ, đổi lịch, hoàn; ai được duyệt trong từng dịch vụ, địa bàn và mức phí?
3. Quyết định áp dụng cho kiện, vận đơn hay phần hàng nào? Khi một kiện đã giao thì phạm vi còn lại được xác định ra sao?
4. Chỉ dẫn nào được ưu tiên khi người gửi và người nhận mâu thuẫn? Ai xác nhận quyền và giải quyết tranh chấp?
5. Mốc nào chặn luồng giữ thông thường? Bằng chứng bàn giao nào làm mốc đó có hiệu lực?
6. Giữ tối đa bao lâu, ai nhận cảnh báo, có được gia hạn không và khi hết hạn phải làm gì?
7. Khi đã duyệt hoàn nhưng chưa xuất, ai có quyền thu hồi? Làm sao kho biết chắc kiện đã được loại khỏi chuyến?
8. Khi mất mạng, hành động nào được phép tiếp tục và hành động nào phải chờ? Ai đối chiếu khi dữ liệu quay lại?
9. COD được phân bổ theo đâu, có cho giao một phần không, chênh lệch tiền chặn bước nào?
10. Bên nào nhận thông báo ở từng mốc? Nội dung có phân biệt “đã tiếp nhận”, “đã chấp thuận”, “đã thực hiện” không?

Kết quả cần là các quy tắc có thể kiểm chứng: điều kiện trước, hành động được phép, bằng chứng cần có, chủ thể chịu trách nhiệm, kết quả sau và cách xử lý khi không đạt. Không cần lặp lại lý thuyết BA chung; giá trị nằm ở việc làm rõ ai được giữ, giữ kiện nào và có thật sự chặn được hàng đi hoàn hay không.

### 8.2. Bộ tiêu chí nghiệm thu gợi ý

| Mã | Điều kiện ban đầu và hành động | Kết quả phải quan sát được |
|---|---|---|
| AC-01 | Kiện chưa giao, hồ sơ đầy đủ; người có quyền duyệt hoàn | Có quyết định và lịch sử duyệt; chưa tự ghi đã bàn giao hoặc đã trả người gửi |
| AC-02 | Tài khoản không có quyền duyệt cố thực hiện | Từ chối thao tác; không đổi quyết định; có dấu vết phù hợp cho kiểm tra |
| AC-03 | Người gửi có quyền xin giữ; mới tiếp nhận, chưa kiểm tra hàng | Hiển thị chờ xử lý; không thông báo đã giữ hoặc gia hạn thành công |
| AC-04 | Kiện đã duyệt hoàn, còn tại kho, có quyền thu hồi và giữ được chấp thuận | Quyết định hoàn hết hiệu lực; kiện được gỡ khỏi kế hoạch chưa chốt; có hạn giữ và bên chịu trách nhiệm |
| AC-05 | Chốt bàn giao bằng phiên bản cũ sau khi AC-04 hoàn tất | Không chốt được; chỉ ra quyết định đã thay đổi; không tạo chứng từ bàn giao có hiệu lực |
| AC-06 | Bàn giao hoàn đã hợp lệ; sau đó chấp thuận giữ thông thường | Bị từ chối; không lùi trạng thái; nếu được hỗ trợ thì tạo ngoại lệ riêng, không cam kết chặn thành công |
| AC-07 | Tác vụ hết hạn chạy lại nhiều lần trên một lệnh giữ | Chỉ phát sinh một hành động hết hạn có hiệu lực; không nhân đôi yêu cầu hoàn hoặc phí |
| AC-08 | Lệnh giữ đã được gia hạn; tác vụ dùng hạn cũ chạy đến | Không đóng lệnh giữ theo hạn cũ; đọc phiên bản mới và lịch sử gia hạn |
| AC-09 | Gửi lại cùng sự kiện quét bàn giao sau mất mạng | Không tạo thêm bàn giao, lần giao, phí hoặc thay đổi COD; trả kết quả nhất quán |
| AC-10 | Hai sự kiện khác mã nhưng nghi cùng một bàn giao | Không mặc nhiên tính hai lần; có quy tắc nhận diện/đối chiếu và lưu được dấu vết |
| AC-11 | Dữ liệu giao thành công đến muộn, mâu thuẫn yêu cầu giữ | Mở đối chiếu; không để hai kết quả cùng có hiệu lực; quyết định cuối dẫn được đến bằng chứng và người xử lý |
| AC-12 | Một kiện đã giao, một kiện còn lại được duyệt hoàn | Không sửa kết quả kiện đã giao; phạm vi hoàn, COD và tổng hợp đơn phản ánh riêng từng phần |
| AC-13 | Đã thu 600.000 đồng, bảng kê nộp 550.000 đồng | Hồ sơ chênh lệch 50.000 đồng; không sửa số đã thu hoặc kết quả giao để che chênh lệch |
| AC-14 | Yêu cầu giữ có hạn nhưng không có chỉ dẫn sau hạn | Thực hiện đúng chính sách hết hạn; không giữ vô thời hạn và không tự ghi đã hoàn |
| AC-15 | Thiết bị kho ngoại tuyến tại điểm cần xác minh quyết định | Không báo chốt trực tuyến thành công; chỉ cho luồng ngoại tuyến nếu được ủy quyền và có cơ chế đối chiếu |
| AC-16 | Kiện chưa được xác định vị trí, có đề nghị hoàn | Không báo đã xuất hoàn; mở tra soát, chỉ định bên chịu trách nhiệm và bước xử lý tiếp |

Với AC-04 và AC-05, nên kiểm thử cả thứ tự ngược lại: bàn giao hoàn chốt trước, yêu cầu giữ chốt sau. Kết quả bắt buộc là chỉ một nhánh thông thường thành công. Kiểm thử cần dùng bằng chứng quét và bảng kê, không chỉ nhìn nhãn trạng thái cuối.

### 8.3. Theo dõi hiệu quả mà không khuyến khích làm sai

Có thể theo dõi thời gian chờ duyệt, yêu cầu giữ quá hạn chưa có hành động tiếp theo, số lần xin giữ sau bàn giao, số kiện vẫn xuất hoàn dù có lệnh giữ hợp lệ, sự kiện trùng gây tác động lặp và hồ sơ chênh lệch COD chưa xử lý. Mỗi chỉ số cần rõ điểm bắt đầu/kết thúc, phạm vi kiện, thời gian làm việc và cách loại bản gửi lại.

Không dùng riêng “tỷ lệ hoàn thấp” để đánh giá chất lượng: giữ hàng quá hạn cũng có thể làm tỷ lệ hoàn tạm thấp nhưng tăng tồn và trễ cam kết. Cần nhìn cùng tuổi tồn, số lần giao lại thực hiện được và khiếu nại do thông báo sai. Không khuyến khích sửa lý do thất bại, đếm lại lần giao hoặc thay đổi dấu thời gian để làm đẹp chỉ số.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Bấm duyệt hoàn rồi báo khách “hàng đã xuất hoàn” | Gộp quyền xử lý với sự kiện vật lý, khiến thông báo sai và khó xác định bên chịu trách nhiệm | Sai: duyệt → đã xuất. Đúng: duyệt → chờ bàn giao; chỉ ghi đã bàn giao khi có kiện, bảng kê, bên giao/nhận và chứng cứ hợp lệ |
| Nhận cuộc gọi xin giữ là lập tức báo đã giữ | Chưa xác minh quyền và hàng; kho có thể đã bàn giao hoàn | Ghi chờ xử lý, kiểm tra quyền, mốc đóng luồng, vị trí và khả năng giữ; chỉ báo chấp thuận sau khi thu hồi/gỡ kế hoạch hoàn thành công |
| Đổi toàn bộ đơn sang giữ/hoàn dù một kiện đã giao | Lấy đơn hàng thay cho phạm vi vật lý, làm mất kết quả giao một phần | Chọn danh sách kiện còn xử lý; giữ nguyên bằng chứng và khoản thu kiện đã giao; tổng hợp đơn từ từng phần |
| Chấp thuận giữ nhưng để kho chốt bảng kê từ phiên bản cũ | Thiếu kiểm tra chỉ dẫn ở điểm bàn giao, tạo hai quyết định mâu thuẫn | Kiểm tra phiên bản và quyền hoàn còn hiệu lực khi chốt; SP-02 phải từ chối và yêu cầu tải lại chỉ dẫn |
| Đếm bản gửi lại là một lần giao/bàn giao mới | Mất mạng làm lặp bản tin; phát sinh lần giao, phí và trách nhiệm giả | Cùng mã sự kiện chỉ tác động một lần; khác mã nhưng cùng mã bàn giao phải đối chiếu chứng cứ; không loại mọi quét chỉ vì cùng kiện |
| Lấy thời điểm nhận bản tin làm thứ tự sự kiện thực tế | Dữ liệu ngoại tuyến đến muộn hoặc đồng hồ lệch, dẫn tới tự đảo giữ/hoàn | Lưu cả thời điểm phát sinh và nhận, đối chiếu bên giao/nhận và chứng từ; mở xung đột khi chưa đủ căn cứ |
| Giảm COD đã thu để khớp số nộp hoặc hoàn tiền chưa từng thu | Gộp nghĩa vụ tiền với kết quả hàng, che thiếu tiền hoặc tạo nghĩa vụ hoàn trả sai | Giữ nguyên số thu có bằng chứng, lập chênh lệch riêng; COD chưa thu của kiện hoàn không ghi thành khoản đã hoàn trả |
| Tác vụ cũ hết hạn sau khi đã duyệt gia hạn | Không kiểm tra hạn và phiên bản hiện hành, tạo đề nghị hoàn sai hoặc lặp | Đọc hạn mới trước tác động; tác vụ chạy lại không nhân đôi yêu cầu/phí; lưu liên kết quyết định gia hạn |

## Bài thực hành

Các ca dưới đây độc lập, không cộng dồn hàng hoặc tiền giữa các ca. Dùng mô hình của bài: việc giữ chỉ có hiệu lực sau khi được chấp thuận; mốc đóng luồng giữ thông thường là bàn giao hoàn thực tế đã xác nhận. Thứ tự bài đi từ phân biệt quyết định, đối chiếu tiền đến xử lý tác vụ cũ và xung đột chứng cứ.

1. **Ca A — Phê duyệt chưa phải xuất hàng.** Kiện K-A được duyệt hoàn, vẫn tại kho và nằm trên bảng kê nháp. Một yêu cầu giữ hợp lệ đến, kho xác nhận còn kiểm soát hàng. **Đầu ra:** liệt kê các bước còn thiếu trước khi thông báo “đã chấp thuận giữ” và viết một tiêu chí nghiệm thu cho lệnh chốt hoàn từ màn hình chưa cập nhật.
2. **Ca B — Giao một phần và tiền lệch.** Dịch vụ cho giao một phần, COD phân bổ K-B1 là 420.000 đồng và K-B2 là 280.000 đồng. K-B1 đã giao, thu đủ 420.000 đồng; bảng kê nộp mới xác nhận 400.000 đồng. K-B2 chưa giao, COD chưa thu và được duyệt hoàn. **Đầu ra:** bảng tách kết quả hàng và tiền cho hai kiện, phép tính chênh lệch và hai việc không được làm để ép khớp dữ liệu.
3. **Ca D — Hết hạn và gửi lại.** Lệnh giữ K-D đã được gia hạn hợp lệ từ 12:00 sang 17:00 cùng ngày. Tác vụ hết hạn phiên bản cũ chạy lúc 12:01, sau đó tự chạy lại. **Đầu ra:** nêu kiểm tra bắt buộc trước tác động và hai tiêu chí nghiệm thu cho lần chạy đầu/lần chạy lại; chỉ ra lịch sử cần giữ.
4. **Ca C — Ngoại tuyến và mốc đóng luồng.** Hệ thống đã chấp thuận giữ K-C. Sau đó một bản ghi ngoại tuyến báo kiện đã được bàn giao hoàn trước thời điểm chấp thuận giữ. Bản ghi có bằng chứng bàn giao cần kiểm tra, nhưng đồng hồ thiết bị chưa được xác minh. **Đầu ra:** bảng xử lý ba giai đoạn (chờ xác minh, kết luận đã bàn giao trước, kết luận chưa có bàn giao hợp lệ), gồm bằng chứng, bên phụ trách và nội dung thông báo; giải thích có được xóa bản ghi hoặc tự hủy giữ chỉ theo dấu thời gian không.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

1. **Ca A:** kiểm tra thẩm quyền thu hồi hoàn, quyết định giữ và hạn giữ; thu hồi hiệu lực hoàn, gỡ khỏi bảng kê chưa chốt, xác nhận trách nhiệm/vị trí lưu. Nếu chưa hoàn tất thì tiếp tục báo đang xử lý, không báo giữ thành công. Tiêu chí mẫu: **Given** K-A đã giữ hợp lệ và quyết định hoàn cũ hết hiệu lực, **When** kho chốt hoàn bằng phiên bản cũ, **Then** từ chối với lý do chỉ dẫn đã thay đổi, không tạo bàn giao. Duyệt hoàn chỉ là quyền xử lý nên chưa đủ chứng minh hàng đã xuất.
2. **Ca B:**

   | Kiện | Kết quả hàng | Kết quả tiền |
   |---|---|---|
   | K-B1 | Đã giao, không thuộc phạm vi hoàn | Đã thu 420.000 đồng, đã nộp xác nhận 400.000 đồng, thiếu 20.000 đồng |
   | K-B2 | Chưa giao, được duyệt hoàn, chưa suy thành đã bàn giao | COD phân bổ 280.000 đồng chưa thu; không tạo bút ghi đã hoàn trả |

   Chênh lệch là 420.000 − 400.000 = **20.000 đồng**. Không đảo kết quả giao K-B1 và không sửa số tiền đã thu để che khoản thiếu, vì đó là các sự kiện đã có căn cứ. Việc chặn xuất K-B2 vì chênh lệch phải theo chính sách riêng, không tự suy hoặc tự giữ hàng để bù tiền.
3. **Ca D:** đọc phiên bản và hạn hiện hành trước khi thực thi. Tiêu chí 1: **Given** gia hạn 17:00 đã duyệt, **When** tác vụ hạn 12:00 chạy lúc 12:01, **Then** không đóng giữ và không tạo đề nghị hoàn từ dữ liệu cũ. Tiêu chí 2: **When** tác vụ cũ chạy lại, **Then** kết quả vẫn không đổi, không nhân đôi yêu cầu/phí. Lịch sử phải thể hiện hạn cũ 12:00, hạn mới 17:00, lý do, người duyệt và phiên bản. Dữ liệu cũ không được hủy một cam kết giữ còn hiệu lực.
4. **Ca C:** không xóa chứng cứ và không quyết định chỉ bằng thời gian thiết bị, vì đồng hồ chưa được kiểm chứng.

   | Giai đoạn | Bằng chứng và bên phụ trách | Xử lý/thông báo |
   |---|---|---|
   | Chờ xác minh | Điều phối/bưu cục phối hợp bên giao, bên nhận và kho đối chiếu mã bàn giao, bảng kê, lịch sử quét, người xác nhận và độ tin cậy thời gian | Mở xung đột, xác định bên thực giữ hàng, chặn bước mâu thuẫn trong khả năng kiểm soát; báo đang xác minh khả năng giữ, không tiếp tục cam kết chắc chắn |
   | Xác nhận đã bàn giao hoàn trước | Người có thẩm quyền kết luận theo chứng cứ bàn giao hợp lệ, đơn vị chặng hoàn xác nhận trách nhiệm | Ghi điều chỉnh có liên kết lịch sử và sự cố chấp thuận giữ không thể thực hiện; báo không giữ được theo luồng thường; chỉ mở chặn hoàn riêng nếu được hỗ trợ và yêu cầu hợp lệ |
   | Chưa có bàn giao hợp lệ, kho xác nhận còn giữ được | Người xử lý kết luận tình trạng bằng chứng; kho xác nhận vị trí và trách nhiệm hiện tại | Ghi kết quả xác minh không xóa bản gốc; kiểm tra hạn/quyền giữ hiện hành rồi xác nhận tiếp tục giữ nếu đủ điều kiện, không suy quyền giữ vô thời hạn |

   Phải chỉ định một người/nhóm theo dõi đến khi kết luận; mọi điều chỉnh lưu căn cứ và người duyệt, không lùi thời gian để làm cho hai luồng có vẻ nhất quán.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao “đã tiếp nhận yêu cầu giữ” không đồng nghĩa “đã bố trí lưu giữ thực tế”?
2. Một vận đơn có hai kiện, một kiện đã giao: chỉ dẫn hoàn cho kiện còn lại làm thay đổi kết quả của kiện đã giao không? Vì sao?
3. Tại sao đưa kiện vào bảng kê nháp chưa phải mốc đóng luồng giữ thông thường của bài?
4. Hai lần quét cùng mã kiện có luôn là quét trùng không? Cần xem thêm dấu hiệu nào?
5. Nếu dịch vụ chưa cho phép giao một phần và chưa phân bổ COD, BA có được chia COD đều theo số kiện để tiếp tục giao không?
6. Hết thời gian chờ duyệt hoặc hết hạn giữ có tự biến thành “đã hoàn về người gửi” không? Cần kiểm chứng điều gì?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Tiếp nhận chỉ tạo hồ sơ chờ xác minh quyền và khả năng thực hiện; lưu giữ thực tế cần bên đang giữ xác nhận hàng/vị trí/trách nhiệm. Gộp hai mốc sẽ làm khách nhận một cam kết chưa thực hiện được.
2. Không. Quyết định chỉ áp dụng đúng kiện còn lại; kiện đã giao có bằng chứng và nghĩa vụ tiền riêng. Đơn được tổng hợp đã giao một phần, không đảo toàn bộ vận đơn về chưa giao.
3. Bảng kê nháp mới là kế hoạch có thể thay đổi. Mốc của bài là bàn giao hoàn thực tế đã xác nhận với bên giao/nhận và chứng cứ; chỉ qua mốc đó mới đóng luồng giữ thông thường.
4. Không. Nhận kho và xuất tuyến là hai bước khác nhau dù cùng kiện. Cần đối chiếu mã sự kiện, mã lần giao/bàn giao, bước nghiệp vụ và bằng chứng để tách gửi lại một hành động khỏi hai hành động thực tế.
5. Không. Chia đều tùy ý làm sai khoản phải thu và cam kết thương mại. Phải mở ngoại lệ, lấy chỉ dẫn/phương án phân bổ được phê chuẩn trước khi giao thêm hoặc hoàn.
6. Không. Hết thời gian chờ duyệt không mặc nhiên được duyệt; hết hạn giữ chỉ kích hoạt bước theo chính sách hiện hành. Muốn ghi đã trả về người gửi vẫn cần hành trình bàn giao và bằng chứng giao trả hợp lệ, không suy từ thời gian hoặc nhãn quyết định.

</details>

## Checklist nghiệm thu

- [ ] Mỗi yêu cầu chỉ rõ kiện thuộc vận đơn/đơn nào; kiện đã giao không bị đưa lại vào phạm vi giữ hoặc hoàn.
- [ ] Hồ sơ xét giữ/hoàn có căn cứ quyền của bên yêu cầu, quyền người duyệt và chính sách dịch vụ đang áp dụng.
- [ ] Thông báo phân biệt tiếp nhận, chấp thuận và lưu giữ thực tế; chỉ gửi cam kết tương ứng bằng chứng hiện có.
- [ ] Lệnh giữ có hạn cụ thể, múi giờ, đơn vị giữ và hành động sau hạn; kiểm tra gia hạn trước khi tác vụ hết hạn thực thi.
- [ ] Khi thu hồi hoàn để giữ, quyết định cũ hết hiệu lực, kiện được gỡ khỏi bảng kê chưa chốt và kho xác nhận khả năng lưu.
- [ ] Kiểm thử cả hai thứ tự giữ/chốt hoàn: chỉ một nhánh thông thường thành công; thao tác phiên bản cũ bị từ chối có lý do.
- [ ] Bàn giao hoàn có mã kiện, bảng kê, bên giao/nhận và bằng chứng; không coi duyệt hoặc bảng kê nháp là đã xuất.
- [ ] Gửi lại sự kiện không tạo thêm lần giao, bàn giao hoặc phí; các bước khác nhau cùng kiện vẫn được lưu riêng.
- [ ] Ca mất kết nối hoặc sai thứ tự có đối chiếu chứng cứ, người phụ trách và thông báo chờ xác minh; không xóa lịch sử.
- [ ] Ca giao một phần tách COD đã thu/chưa thu, số nộp và chênh lệch; không đổi kết quả giao hay bù trừ phí khi chưa được phép.
- [ ] Kiện đã bàn giao hoàn không được giữ theo luồng thường; ngoại lệ chặn hoàn, nếu có, phải có quyền và xác nhận khả năng thực hiện.
- [ ] Hồ sơ bằng chứng chỉ chứa dữ liệu cần thiết, quyền xem phù hợp và lịch sử điều chỉnh truy vết được người/căn cứ phê chuẩn.

## Kết luận

Phê duyệt chuyển hoàn là cấp quyền xử lý, còn bàn giao hoàn là sự kiện thực tế cần bằng chứng. Giữ để giao tiếp chỉ có giá trị khi đúng thẩm quyền, đúng phạm vi kiện, có thời hạn và thực sự kiểm soát được hàng. Phân tích tốt phải nối được quyết định với nhật ký quét, trách nhiệm qua bàn giao và sổ COD, kể cả khi dữ liệu trùng, đến muộn hoặc hàng chỉ giao được một phần. Không dùng việc đổi nhãn trạng thái để thay thế xác minh hàng, chứng từ hoặc nghĩa vụ tiền.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu khái niệm, dữ liệu chứng cứ và chính sách của dịch vụ cụ thể; không thay thế hợp đồng đang áp dụng. Trang gốc chính thức được dẫn để tìm đúng tài liệu/quốc gia khi đường dẫn con hoặc điều khoản dịch vụ thay đổi; không suy chính sách của một hãng thành quy tắc chung.

1. **[UPS — Delivery Intercept](https://www.ups.com/):** tra cứu dịch vụ yêu cầu thay đổi xử lý khi kiện đang trên đường, các lựa chọn liên quan trả người gửi/giữ và giới hạn thực hiện; dùng để phân biệt yêu cầu với kết quả được xác nhận.
2. **[FedEx — Conditions of Carriage / Service Guide](https://www.fedex.com/):** tra cứu điều khoản hàng không giao được, giao lại, chuyển hướng và trả người gửi theo thị trường/dịch vụ; dùng khi xác định bên có quyền chỉ dẫn, phí và ngoại lệ giữ/hoàn.
3. **[GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/):** tra cứu chuẩn sự kiện truy xuất về đối tượng, thời điểm, địa điểm và bước nghiệp vụ; dùng để đặc tả nhật ký quét và chứng cứ bàn giao thay vì chỉ lưu trạng thái cuối. Chuẩn sự kiện không tự cấp quyền giữ hoặc hoàn hàng.
