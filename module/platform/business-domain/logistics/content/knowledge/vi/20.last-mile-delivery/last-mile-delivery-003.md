# Xác định người có quyền nhận hàng tại địa chỉ giao

> **Trọng tâm bài học:** xác định người được nhận từng kiện tại đúng điểm giao và nối căn cứ quyền nhận với nhật ký quét, bằng chứng giao hàng và COD. **Nguyên tắc cốt lõi:** chỉ bàn giao khi toàn bộ điều kiện của kiện và lần giao đều đạt; có mặt tại địa chỉ, ký nhận hoặc trả tiền không tự tạo ra quyền nhận.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt người nhận được chỉ định, người nhận thay và người thanh toán.
2. Lập ma trận quyền nhận theo kiện, địa chỉ, người chỉ định và điều kiện giao.
3. Xác định dữ liệu, bằng chứng và trách nhiệm qua lần bàn giao cuối.
4. Viết quy tắc chuyển trạng thái và tiêu chí nghiệm thu cho giao một phần, quét trùng, sự kiện sai thứ tự, mất kết nối và lệch COD.
5. Liệt kê những quyết định nghiệp vụ phải được chốt trước khi xây dựng màn hình xác nhận giao.

## 1. Bài toán nghiệp vụ: đúng địa chỉ chưa đồng nghĩa đúng người nhận

Trong giao hàng chặng cuối, tài xế có thể gặp người đứng tên nhận, người nhà, lễ tân, bảo vệ hoặc một người tự nhận là đồng nghiệp của khách. Mỗi người đều có thể ở đúng địa chỉ nhưng không mặc nhiên có quyền nhận mọi kiện hàng gửi đến đó. Một lần bàn giao thiếu căn cứ có thể dẫn đến khiếu nại giao nhầm, khó thu hồi hàng và khó xác định trách nhiệm giữa bên gửi, đơn vị vận chuyển và người nhận.

Bài toán cần phân tích không phải chỉ là thêm trường “Tên người ký nhận”. Cần xác định:

- Ai được nhận kiện nào, theo nguồn chỉ định nào và trong thời hạn nào?
- Tại điểm giao nào việc nhận thay có hiệu lực?
- Điều kiện nào phải hoàn tất trước khi hàng rời sự kiểm soát của tài xế?
- Bằng chứng nào đủ để chấp nhận bàn giao và xử lý tranh chấp?
- Khi không xác minh được quyền nhận, hàng, tiền và lần giao phải ở trạng thái nào?

**Nguyên tắc cốt lõi:** chỉ bàn giao khi người nhận thực tế đáp ứng chính sách nhận hàng áp dụng cho đúng kiện tại đúng lần giao. Việc có mặt ở địa chỉ, biết tên khách, trả tiền COD hoặc ký vào màn hình không tự tạo ra quyền nhận.

Bài này dùng hàng hóa thông thường và dữ liệu giả lập. Các quy tắc là mẫu thiết kế nghiệp vụ để BA xác nhận với doanh nghiệp, không phải quy định pháp luật chung hay chính sách mặc định của mọi hãng vận chuyển.

## 2. Phạm vi phân tích

Phạm vi bắt đầu khi tài xế chuẩn bị xác minh người nhận tại điểm giao và kết thúc khi kết quả bàn giao được ghi nhận hoặc việc bàn giao bị dừng. Không đi sâu thiết kế tuyến đường, thuật toán định danh hay quy trình hoàn hàng toàn phần. Các vấn đề đó chỉ được nhắc khi chúng làm thay đổi quyền giữ hàng, tiền hoặc trách nhiệm của bên liên quan.

## 3. Phân biệt đối tượng và đơn vị kiểm soát

| Đối tượng | Ý nghĩa trong bài | Không được suy diễn |
|---|---|---|
| Đơn hàng | Yêu cầu mua hoặc giao một tập hàng hóa của khách | Một người được nhận một phần không có nghĩa được nhận cả đơn |
| Kiện hàng | Đơn vị vật lý có mã để quét và bàn giao | Quét một kiện không chứng minh đã giao các kiện còn lại |
| Vận đơn | Hồ sơ vận chuyển liên kết bên gửi, điểm giao, dịch vụ và các kiện theo mô hình doanh nghiệp | Một vận đơn có nhiều kiện không bắt buộc phải có cùng kết quả bàn giao |
| Lần giao | Một lần thực hiện giao có mã riêng, người thực hiện và kết quả | Thất bại lần trước không làm mất lịch sử; lần sau phải xác minh lại điều kiện còn hiệu lực |
| Người nhận được chỉ định | Người hoặc vai trò nhận hàng được ghi trong chỉ dẫn hợp lệ | Tên hiển thị trên nhãn chưa đủ giải quyết mọi trường hợp trùng tên hoặc thay đổi chỉ dẫn |
| Người nhận thực tế | Người trực tiếp tiếp nhận kiện khi bàn giao | Có thông tin người này trong POD không tự chứng minh họ được ủy quyền |
| Người thanh toán | Người thực hiện trả COD | Có thể khác người nhận; trả tiền không cấp quyền nhận |
| Chỉ định nhận thay | Sự cho phép có phạm vi, nguồn xác thực, thời hạn và điều kiện | Không nên được hiểu là quyền chung cho mọi kiện, mọi địa chỉ hoặc mọi lần giao |
| Bằng chứng giao hàng, gọi tắt POD | Bộ chứng cứ về việc bàn giao thực tế | Ảnh trước cửa hoặc một chữ ký đơn lẻ không thay thế toàn bộ điều kiện giao |

Địa chỉ có thể chứa nhiều tầng ý nghĩa: tòa nhà, quầy tiếp nhận chung, tầng làm việc, căn hộ. “Đã đến tòa nhà” và “đã đến điểm bàn giao được thỏa thuận” phải được phân biệt. Nếu dịch vụ yêu cầu giao tới căn hộ, việc bảo vệ có quyền nhận thư từ chung không tự cho phép tài xế kết thúc ở cổng.

## 4. Tách bốn câu hỏi thường bị gộp thành một

### 4.1. Đây có phải điểm giao được chấp nhận không?

Đối chiếu địa chỉ trên vận đơn và chỉ dẫn đang có hiệu lực. Một đề nghị “mang sang nhà bên cạnh” là thay đổi điểm giao, không chỉ là đổi người ký. Cần kiểm tra ai có quyền yêu cầu thay đổi đó và thay đổi có được dịch vụ cho phép hay không.

### 4.2. Người đang đứng trước tài xế là ai?

Xác định vai trò hoặc danh tính ở mức chính sách yêu cầu: người đứng tên, người nhà được chỉ định, nhân viên quầy tiếp nhận được doanh nghiệp nhận hàng chấp thuận. Không nên thu thập giấy tờ hay ảnh chân dung vượt quá nhu cầu xác minh đã thống nhất.

### 4.3. Người đó có quyền nhận kiện này không?

Quyền nhận là kết quả đối chiếu người nhận thực tế với chỉ định hợp lệ và giới hạn dịch vụ. Người nhà có thể chỉ được nhận kiện K01. Lễ tân có thể chỉ được nhận kiện trả trước. Một người được gọi tên cũng có thể bị giới hạn tại một địa điểm và một khoảng thời gian cụ thể.

### 4.4. Việc bàn giao có đáp ứng đủ điều kiện không?

Ngay cả người có quyền nhận vẫn có thể chưa đủ điều kiện bàn giao nếu chưa thu đúng COD, chưa hoàn tất kiểm tra bắt buộc hoặc chưa có bằng chứng cần thiết. Kết quả cần là **đủ điều kiện bàn giao**, không chỉ là “đã xác thực OTP”.

Một biểu thức nghiệp vụ tham khảo:

```text
Được bàn giao kiện
= Đúng kiện đang thuộc lần giao
  VÀ Điểm giao hợp lệ
  VÀ Người nhận đáp ứng chính sách quyền nhận còn hiệu lực
  VÀ Điều kiện COD đã đạt, nếu có
  VÀ Điều kiện kiểm tra và bằng chứng bắt buộc đã đạt
  VÀ Không có lệnh giữ hàng hoặc xung đột chưa được giải quyết
```

Đây là mô hình ra quyết định để thảo luận với vận hành, không phải quy tắc chung cho mọi loại dịch vụ.

## 5. Ma trận người nhận và nguồn quyền

BA nên lập ma trận cùng chủ dịch vụ, vận hành giao nhận, chăm sóc khách hàng và bộ phận xử lý khiếu nại. Cần ghi cả người được chỉ định lẫn chủ thể có quyền đưa ra chỉ định đó.

| Người nhận thực tế | Căn cứ quyền nhận có thể chấp nhận trong chính sách mẫu | Điều kiện cần làm rõ | Khi không đủ căn cứ |
|---|---|---|---|
| Người đứng tên nhận | Chỉ định trên hồ sơ đang hiệu lực, kèm cách xác minh theo dịch vụ | Trùng tên, đổi số liên hệ, điều kiện nhận đích danh | Tạm dừng, xác minh qua kênh đã đăng ký |
| Người nhà được chỉ định | Chỉ định nhận thay từ chủ thể được phép | Đúng người, đúng kiện, đúng điểm giao, còn thời hạn | Không tự suy ra quyền từ quan hệ gia đình |
| Lễ tân hoặc quầy tiếp nhận | Thỏa thuận nhận tại quầy hoặc chỉ định hợp lệ cho kiện cụ thể | Vai trò nào được nhận; COD có được phép; bàn giao tại quầy đã kết thúc trách nhiệm vận chuyển hay chưa | Không coi đồng phục hoặc bàn lễ tân là bằng chứng duy nhất |
| Bảo vệ tòa nhà | Chính sách dịch vụ cho phép và nguồn chỉ định được xác thực | Điểm giao, người giữ hàng tiếp theo và bằng chứng bàn giao | Không tự để hàng ở chốt bảo vệ |
| Đồng nghiệp | Chỉ định có phạm vi của người hoặc tổ chức được quyền cho phép | Văn phòng có cơ chế nhận tập trung hay chỉ định từng cá nhân | Không dùng câu “tôi làm cùng công ty” để đóng giao |
| Hàng xóm | Chỉ định rõ và dịch vụ cho phép đổi điểm hoặc nhận thay | Địa chỉ thay thế, phạm vi kiện và trách nhiệm lưu giữ | Không bàn giao theo đề nghị miệng của người lạ |
| Không có người tiếp nhận | Một quy trình giao không tiếp xúc riêng, nếu dịch vụ có hỗ trợ | Nơi đặt, sự đồng ý, giới hạn dịch vụ và chứng cứ | Không giả lập người nhận hoặc dùng chữ ký của tài xế |

Trong bài này, giao không tiếp xúc không được coi là một người nhận thay. Nếu doanh nghiệp có dịch vụ đó, phải thiết kế nhánh riêng. Sự cho phép nhận thay và sự cho phép đặt hàng không có người trông giữ là hai quyết định khác nhau.

### Phân quyền thay đổi chỉ dẫn

Không nên để tài xế tự sửa người nhận rồi dùng chính dữ liệu mình sửa làm căn cứ xác nhận giao. Ma trận phê duyệt cần chỉ rõ:

- Bên gửi có được cấm nhận thay hay yêu cầu người nhận đích danh không?
- Người nhận được phép chỉ định người khác đến mức nào trong giới hạn hợp đồng dịch vụ?
- Chăm sóc khách hàng chỉ ghi nhận đề nghị hay có quyền phê duyệt ngoại lệ?
- Ai được đổi địa chỉ, miễn điều kiện COD hoặc giải quyết xung đột chỉ dẫn?
- Khi thay đổi đã được duyệt, làm thế nào để tài xế nhận đúng phiên bản?

Không giả định rằng chỉ dẫn mới nhất luôn thắng. Chỉ dẫn mới phải đến từ đúng chủ thể có quyền và không vượt giới hạn dịch vụ. Ví dụ, yêu cầu nhận thay của khách không tự vượt qua điều kiện nhận đích danh mà bên gửi đã đặt hợp lệ.

## 6. Dữ liệu cần có cho một chỉ định nhận thay

Một ghi chú tự do như “gửi lễ tân” rất khó dùng để quyết định và đối soát. Có thể vẫn giữ ghi chú phục vụ vận hành, nhưng những điều kiện quan trọng nên được thể hiện có cấu trúc.

| Nhóm dữ liệu | Nội dung cần có | Mục đích nghiệp vụ |
|---|---|---|
| Định danh chỉ định | Mã chỉ định, phiên bản, trạng thái | Phân biệt chỉ định đã thu hồi với chỉ định thay thế |
| Phạm vi hàng | Mã vận đơn và danh sách mã kiện được nhận | Ngăn áp quyền của một kiện sang cả đơn |
| Người cấp quyền | Chủ thể yêu cầu, căn cứ chủ thể đó có quyền, kênh đã xác thực | Truy vết ai thực sự cho phép |
| Người được nhận | Cá nhân hoặc vai trò được phép, thuộc tính đối chiếu tối thiểu | Tài xế biết cần xác minh điều gì |
| Điểm bàn giao | Địa chỉ và vị trí nhận được chấp nhận | Không biến nhận thay thành đổi địa chỉ không kiểm soát |
| Hiệu lực | Thời điểm bắt đầu, hết hạn, thời điểm thu hồi nếu có | Quyết định còn được dùng tại lúc bàn giao hay không |
| Điều kiện | Nhận toàn bộ hay từng kiện; COD; yêu cầu OTP hoặc xác nhận bổ sung | Tránh hiểu “có tên” là đủ điều kiện |
| Kiểm soát sử dụng | Những kiện đã sử dụng chỉ định, lần giao liên quan | Không dùng lại quyền đã hết phạm vi |
| Lịch sử | Ai tạo, ai duyệt, lúc nào, lý do sửa hoặc thu hồi | Giải thích được quyết định sau khi có khiếu nại |

Nếu cho phép một chỉ định áp dụng nhiều kiện, cần theo dõi việc sử dụng theo từng kiện. Nhận K01 không tự tiêu thụ quyền nhận K02, cũng không tự hoàn tất quyền đối với K02. Nếu chính sách yêu cầu chỉ nhận toàn bộ cùng lúc thì phải nêu rõ ngay từ đầu và ngăn bàn giao tách.

### OTP có ý nghĩa gì?

OTP chỉ có giá trị theo mục đích và phạm vi được thiết kế. Mã dùng xác nhận thay đổi số điện thoại không được tự dùng làm bằng chứng giao hàng. Người có OTP cũng không mặc nhiên có quyền nhận nếu điều kiện nhận đích danh chưa được đáp ứng.

Nếu dùng OTP cho bàn giao, BA phải làm rõ:

- Mã được gửi tới kênh liên hệ nào đã đăng ký và để xác nhận hành động gì?
- Mã gắn với vận đơn, kiện hay nhóm kiện nào và người nhận thực tế nào?
- Mã có hạn dùng, giới hạn thử, cơ chế cấp lại và thu hồi thế nào?
- Cấp lại mã có làm mã cũ hết hiệu lực không?
- Sự kiện xác nhận được ghi lại ra sao mà không lưu mã bí mật dạng đọc được trong nhật ký?

Tài xế không được yêu cầu mã đăng nhập tài khoản, mật khẩu hoặc mã xác thực cho mục đích khác để thay cho xác nhận giao. Khi thiết kế POD, lưu kết quả và mã tham chiếu xác minh phù hợp, không đưa mã bí mật vào ảnh hoặc ghi chú.

## 7. Luồng bàn giao và chuyển trách nhiệm

```mermaid
flowchart TD
    A["Quét kiện trong lần giao đang mở"] --> B{"Đúng kiện và điểm giao?"}
    B -->|Không| X["Dừng bàn giao và ghi lý do; tài xế còn giữ kiện"]
    B -->|Có| C["Tra cứu quyền nhận hiện hành qua kênh được phép"]
    C --> D{"Xác minh được quyền còn hiệu lực?"}
    D -->|Không hoặc mất kết nối| X
    D -->|Có| E{"Đạt COD và có thể hoàn tất POD bắt buộc?"}
    E -->|Không| X
    E -->|Có| F["Hoàn tất xác nhận và trao đúng kiện"]
    F --> G["Ghi sự kiện bàn giao, POD và khoản thu thực tế"]
    G --> H{"Đồng bộ được và chuỗi căn cứ nhất quán?"}
    H -->|Có| I["Chấp nhận kết quả từng kiện và tổng hợp lần giao"]
    H -->|Chưa| J["Giữ thực tế đã trao; chờ đồng bộ hoặc xử lý xung đột"]
    J --> K["Gửi lại cùng mã sự kiện và kiểm tra căn cứ"]
    K --> H
```

Nhánh dừng trước bàn giao không tự là khách từ chối hoặc vắng mặt. Nhánh chờ sau trao hàng không được hiển thị rằng tài xế vẫn giữ kiện; khi đồng bộ, quét trùng và sự kiện cũ phải được đối chiếu thay vì tạo lần bàn giao hay khoản thu mới.

### 7.1. Trước khi gặp người nhận

1. Tài xế nhận danh sách kiện đang giữ và lần giao đang mở.
2. Kiểm tra địa chỉ, phiên bản chính sách nhận hàng, COD từng kiện và cảnh báo giữ hàng.
3. Nắm chỉ định nhận thay đang hiệu lực. Ứng dụng cần làm nổi bật giới hạn, chẳng hạn “chỉ K01, không áp dụng K02”, thay vì chỉ hiện một biểu tượng được phép nhận thay.
4. Khi thiếu dữ liệu quan trọng hoặc không thể xác minh điều kiện bắt buộc, xác định ngay nhánh xử lý, không để tài xế tự đoán tại cửa.

### 7.2. Tại điểm giao

1. Quét đúng kiện để đối chiếu với lần giao; quét chỉ nhận diện kiện, chưa phải là giao thành công.
2. Xác định người nhận thực tế và vai trò nhận.
3. Đối chiếu quyền nhận, điểm giao và thời hạn chỉ định. Nếu có mâu thuẫn, dừng bàn giao để xác minh.
4. Thực hiện kiểm tra hàng theo dịch vụ đã thỏa thuận, không tự mở rộng quyền mở kiện.
5. Thu hoặc xác nhận đúng COD theo phương thức được phép. Tách người trả tiền khỏi người nhận nếu hai người khác nhau.
6. Hoàn tất xác nhận cần có, trao hàng và ghi nhận bằng chứng bàn giao tại thời điểm thực tế. Bộ thao tác nên gắn chặt với việc trao hàng, không cho ký nhận trước rồi chở hàng đi nơi khác.
7. Ghi kết quả từng kiện, tổng hợp kết quả lần giao và giữ nguyên dấu vết hàng chưa giao.

### 7.3. Sau bàn giao

- Kiện đã bàn giao có người nhận thực tế, căn cứ quyền nhận và POD liên kết.
- Kiện chưa bàn giao vẫn thuộc người hoặc đơn vị đang giữ; phải ghi rõ tài xế còn giữ hay đã bàn giao lại kho bằng sự kiện riêng.
- COD đã thu vào bảng kê của đúng người thu và đúng kiện. “Đã thu từ khách” chưa có nghĩa “đã nộp về đơn vị”.
- Khiếu nại không làm xóa bằng chứng gốc. Kết quả xác minh và sửa sai phải là lịch sử bổ sung có người chịu trách nhiệm.

Nếu thỏa thuận xác định quầy tiếp nhận là điểm hoàn tất dịch vụ, POD phải cho thấy hàng được giao cho quầy theo căn cứ đó. Nếu quầy chỉ giữ hộ để chuyển nội bộ trước điểm giao cuối, không nên đóng giao cuối cùng bằng cùng một trạng thái. Cần chốt ranh giới trách nhiệm thay vì dùng một chữ “lễ tân” cho hai mô hình khác nhau.

## 8. Quy tắc nghiệp vụ và bảng quyết định

### 8.1. Bộ quy tắc mẫu

| Mã | Quy tắc |
|---|---|
| QN-01 | Quyền nhận phải được đánh giá cho từng kiện; chỉ tổng hợp lên vận đơn hoặc đơn hàng sau khi biết kết quả tất cả các kiện liên quan. |
| QN-02 | Người có mặt tại địa chỉ hoặc người thanh toán không được tự coi là người có quyền nhận. |
| QN-03 | Chỉ định nhận thay chỉ có hiệu lực trong phạm vi người, kiện, điểm giao, thời gian và giới hạn dịch vụ đã duyệt. |
| QN-04 | Quyền đã hết hạn hoặc bị thu hồi trước bàn giao không cho phép giao tiếp, kể cả tài xế đã xem chỉ định trước đó. |
| QN-05 | Nếu người thực tế khác người được phép hoặc dữ liệu không đủ đối chiếu, phải ghi lý do dừng và xác minh qua kênh được phép. |
| QN-06 | Điều kiện COD và quyền nhận là hai điều kiện độc lập; đạt điều kiện này không bù cho điều kiện kia. |
| QN-07 | Không được đánh dấu giao thành công chỉ từ sự kiện quét mã, cuộc gọi không có xác nhận đủ điều kiện hoặc ảnh tại địa chỉ. |
| QN-08 | Quét trùng hoặc gửi lại cùng sự kiện không tạo thêm lần giao thành công, khoản thu COD hay việc sử dụng chỉ định. |
| QN-09 | Sự kiện đến hệ thống sai thứ tự không được tự làm lùi hoặc ghi đè trạng thái đã được xác lập hợp lệ. |
| QN-10 | Không có cơ chế xác minh ngoại tuyến được duyệt thì mất kết nối ở bước bắt buộc xác minh là lý do tạm dừng bàn giao. |
| QN-11 | Mọi ghi nhận người nhận thực tế, căn cứ quyền nhận và điều chỉnh kết quả đều phải truy vết được người thao tác và thời điểm. |
| QN-12 | Nếu hàng đã bị trao nhầm hoặc trao khi chưa đủ điều kiện, phải ghi nhận sự cố thực tế; không hợp thức hóa bằng cách sửa ngược thời gian chỉ định. |

### 8.2. Bảng quyết định tại điểm giao

Các dòng dưới đây áp dụng sau khi xác nhận đúng kiện, đúng điểm giao và không có lệnh giữ hàng. “Đủ” gồm cả quyền nhận và phương thức xác minh mà dịch vụ yêu cầu.

| Quyền của người thực tế | Điều kiện COD | POD bắt buộc | Quyết định |
|---|---|---|---|
| Đủ | Đã đạt hoặc không có COD | Có thể hoàn tất đúng quy trình | Cho phép bàn giao, ghi nhận theo từng kiện |
| Đủ | Chưa đạt | Có thể hoàn tất | Chưa bàn giao; xử lý tiền theo quy trình, không đóng giao |
| Đủ | Đã đạt | Không thể thu bằng chứng bắt buộc | Dừng bàn giao và xác minh ngoại lệ, không tạo POD giả |
| Chưa xác minh được | Đã trả tiền | Có chữ ký hoặc ảnh | Chưa đủ điều kiện; xử lý khoản tiền theo quy trình riêng |
| Hết hạn hoặc bị thu hồi | Bất kỳ | Bất kỳ | Không bàn giao theo chỉ định cũ |
| Chỉ có quyền nhận một phần | Đạt đối với phần được nhận | Đủ cho phần đó | Chỉ giao phần được phép nếu dịch vụ cho tách; ghi phần còn lại chưa giao |
| Chỉ có quyền nhận một phần | Không tách được COD hoặc dịch vụ cấm tách | Bất kỳ | Chưa giao; cần quyết định hợp lệ trước khi tiếp tục |

Quyết định “chưa giao” không tự đồng nghĩa “khách từ chối”. Các lý do như không xác minh được quyền nhận, không đủ tiền, sai địa chỉ và người nhận từ chối cần tách riêng để điều phối đúng lần tiếp theo.

## 9. Thiết kế trạng thái không che mất thực tế

Một trường “Trạng thái giao hàng” thường không đủ. Nên phân biệt ít nhất bốn chiều thông tin:

| Chiều theo dõi | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| Quyền nhận trong lần giao | Chưa kiểm tra, đã xác minh, không đạt, chờ xử lý xung đột | Có đủ căn cứ giao cho người đang nhận hay không |
| Bàn giao kiện | Chưa bàn giao, đã bàn giao, phát sinh sự cố bàn giao | Ai đang nắm giữ kiện theo thực tế và chứng cứ |
| Kết quả lần giao | Đang thực hiện, thành công, một phần, không thành công | Kết quả tổng hợp của lần thực hiện này |
| COD | Chưa thu, đã thu, chờ đối soát, có chênh lệch, đã nộp theo bảng kê | Dòng tiền, độc lập với việc hệ thống đã đóng giao hay chưa |

Đây là các chiều trạng thái minh họa, không phải yêu cầu tạo một bộ enum chung cho mọi đối tượng. Phải chốt ý nghĩa từng giá trị, tác nhân được cập nhật và bằng chứng bắt buộc.

### Những chuyển trạng thái cần ngăn

- Từ “đã quét tại điểm giao” sang “đã bàn giao” chỉ vì người dùng bấm hoàn tất tuyến.
- Từ “không đạt quyền nhận” sang “đã giao” khi không có sự kiện xác minh mới hoặc quyết định ngoại lệ hợp lệ.
- Từ “đã bàn giao” về “chưa bàn giao” vì một sự kiện cũ đến muộn.
- Từ “đã thu COD” thành “chưa thu” để làm sạch màn hình khi giao chưa được chấp nhận.
- Từ vận đơn “giao một phần” thành “giao đủ” khi mới có POD cho một kiện.

Nếu hàng đã thực sự rời tay tài xế nhưng bằng chứng chưa đủ hoặc quyền nhận đang tranh chấp, phải thể hiện tình trạng thực tế và mở xử lý sự cố. Không nên gán “chưa giao, tài xế đang giữ” chỉ để hệ thống cân bằng, vì điều đó tạo dữ liệu sai cho điều phối và truy tìm hàng.

## 10. Nhật ký quét mã, POD và COD phải khớp nhau

### 10.1. Nhật ký quét và sự kiện bàn giao

Nhật ký nên giúp trả lời: kiện nào, thuộc lần giao nào, do ai xử lý, xảy ra khi nào, được nhận vào hệ thống khi nào, trên cơ sở chỉ định phiên bản nào. Mã sự kiện ổn định giúp phân biệt gửi lại do mất mạng với hai thao tác thực tế khác nhau.

Sự kiện nghiệp vụ có thể gồm:

```text
Đã quét kiện tại điểm giao
Đã kiểm tra quyền nhận theo chỉ định và phiên bản cụ thể
Đã xác nhận điều kiện COD
Đã bàn giao kiện cho người nhận thực tế
Không thể bàn giao: quyền nhận chưa được xác minh
Đã tiếp nhận sự cố hoặc yêu cầu điều chỉnh
```

Không bắt buộc mọi sự kiện phải đến máy chủ đúng trình tự. Tuy nhiên, kết quả giao được chấp nhận phải có chuỗi căn cứ nhất quán. Khi thiếu mắt xích, hệ thống giữ trạng thái chờ xác minh và cảnh báo vận hành; không tự bịa sự kiện còn thiếu.

### 10.2. Nội dung POD theo chính sách mẫu

- Mã kiện, vận đơn, lần giao và mã sự kiện bàn giao.
- Người nhận thực tế ở mức dữ liệu cần thiết; vai trò nhận thay nếu có.
- Mã chỉ định, phiên bản hoặc căn cứ chính sách cho phép nhận.
- Người bàn giao, thời điểm thực tế và thời điểm đồng bộ.
- Điểm bàn giao phù hợp với thỏa thuận và cách xác minh đã áp dụng.
- Bằng chứng ký nhận, kết quả OTP hoặc hình thức khác theo dịch vụ.
- Phạm vi kiện được nhận, ghi chú tình trạng hoặc phần không nhận khi có hỗ trợ giao tách.

Không mặc định phải có tất cả ảnh, chữ ký, định vị và giấy tờ cho mọi lần giao. Chỉ thu loại bằng chứng cần thiết và được phép. Định vị cho thấy thiết bị ở khu vực nào, không chứng minh người trước thiết bị có quyền nhận. Ảnh kiện hàng không nên vô tình chứa nhãn các đơn khác, giấy tờ cá nhân hoặc nội dung riêng tư trong nhà khách.

### 10.3. Liên kết với bảng kê COD

Mỗi khoản thu cần gắn được với kiện hoặc phần thu đã được phê duyệt, lần giao, người thu, số tiền phải thu, số đã thu, phương thức và tham chiếu thanh toán. Bảng kê nộp tiền là bước khác với thu tiền từ khách.

Nếu người trả tiền khác người nhận, ghi hai vai trò riêng. Một giao dịch trả đủ tổng tiền cũng không cho phép bàn giao kiện ngoài phạm vi quyền nhận. Ngược lại, POD hợp lệ không chứng minh tài xế đã thu đủ hoặc đã nộp tiền.

Khi lệch COD:

1. Bảo toàn số phải thu và số thực thu, không tự sửa số phải thu để khớp.
2. Nếu chưa trao hàng, dừng bàn giao phần chưa đạt điều kiện theo chính sách.
3. Nếu đã trao hàng, ghi nhận sự cố tiền hoặc bàn giao tương ứng và giao người xử lý rõ ràng.
4. Mọi hoàn tiền, thu bổ sung hoặc điều chỉnh phải theo quy trình được phê duyệt, có tham chiếu đến giao dịch gốc.

## 11. Xử lý các tình huống biên

### Giao một phần

Chỉ giao tách nếu dịch vụ cho phép, quyền nhận xác định được theo kiện và COD phân bổ hợp lệ. Không để tài xế tự chia COD theo số kiện, trọng lượng hoặc ước lượng giá trị. Kiện chưa giao phải có lý do và nơi đang giữ, không nằm lẫn trong POD của phần đã giao.

### Quét trùng và gửi lại xác nhận

Quét lần hai có thể chỉ là thao tác kiểm tra, không phải lần bàn giao mới. Nếu cùng mã sự kiện được gửi lại, hệ thống trả kết quả đã xử lý, không cộng COD hay số kiện. Nếu hai sự kiện khác mã cùng báo giao một kiện cho hai người khác nhau, cần mở xung đột để xác minh, không coi cả hai là hợp lệ chỉ vì khác mã.

### Cập nhật sai thứ tự

Thời điểm máy chủ nhận sự kiện không nhất thiết là thời điểm nghiệp vụ xảy ra. Cần giữ cả hai và tham chiếu lần giao. Sự kiện “đã đến điểm giao” gửi muộn sau POD không được làm kiện quay về đang giao. Với đồng hồ thiết bị sai hoặc thời điểm bàn giao mâu thuẫn thời hạn ủy quyền, cần đưa vào kiểm tra; không chọn bản có thời gian lớn nhất để tự quyết.

### Mất kết nối

Mẫu chính sách trong bài yêu cầu kiểm tra quyền nhận hiện hành qua hệ thống trước khi bàn giao. Vì vậy, nếu mất mạng ở bước đó, tài xế chưa giao và ghi lý do kỹ thuật phù hợp, không ghi khách vắng nhà khi khách đang có mặt.

Nếu doanh nghiệp muốn giao ngoại tuyến, đó phải là một quyết định riêng về rủi ro vận hành: dữ liệu quyền được lưu trước có thể đã bị thu hồi; OTP trực tuyến có thể chưa kiểm chứng; tiền có thể chưa được xác nhận. Cần xác định loại hàng và điều kiện được phép, thời hạn dữ liệu, bằng chứng tại chỗ và cách giải quyết xung đột. Không coi ảnh chụp màn hình chỉ định cũ là cơ chế xác minh ngoại tuyến mặc định.

Trường hợp đã kiểm tra đủ điều kiện và đã trao hàng nhưng thiết bị mất mạng lúc gửi POD: lưu sự kiện thực tế để đồng bộ lại, thể hiện “chờ đồng bộ/xác nhận” thay vì yêu cầu giao hoặc thu tiền lần nữa. Khi dữ liệu được nhận, đối chiếu chuỗi căn cứ và xử lý xung đột nếu có.

### Thay đổi hoặc thu hồi quyền sát thời điểm giao

Nếu chỉ định bị thu hồi trước khi bàn giao và hệ thống đã xác nhận việc thu hồi, không được dùng phiên bản cũ. Nếu xuất hiện tranh chấp về thứ tự thu hồi và trao hàng, bảo toàn bằng chứng thời gian, phiên bản đã được kiểm tra và lịch sử liên lạc; chuyển cho người có thẩm quyền quyết định trách nhiệm. Không cấp một chỉ định mới có hiệu lực lùi để che sự cố.

### Tài xế không liên lạc được chủ thể cấp quyền

Không có phản hồi không phải là đồng ý. Tài xế dùng kênh đã đăng ký hoặc chuyển hỗ trợ theo quy trình. Không nhận số liên hệ mới từ người lạ tại cửa rồi coi cuộc gọi đó là xác nhận của người đứng tên. Việc đổi kênh liên hệ cần xác minh riêng.

### Giao nhầm đã xảy ra

Ghi nhận người nhận thực tế theo thông tin được phép thu, kiện liên quan, số tiền thực thu và bằng chứng gốc. Ngừng đóng tiếp các kiện khác theo cùng căn cứ sai. Chuyển đầu mối xử lý sự cố để phối hợp các bên theo thẩm quyền; không tự xóa POD, ký thay hoặc sửa tên người nhận cho khớp nhãn.

## 12. Sản phẩm mẫu: lễ tân chỉ được nhận một kiện

### 12.1. Dữ kiện giả lập

Một đơn hàng `DH-24017` có ba dòng hàng thông thường, đóng thành hai kiện trên vận đơn `VD-24017`:

| Kiện | Nội dung | COD được bên có thẩm quyền phân bổ sẵn |
|---|---|---:|
| K01 | Hai dòng hàng | 650.000 đồng |
| K02 | Một dòng hàng | 350.000 đồng |
| **Tổng** | **Ba dòng hàng** | **1.000.000 đồng** |

Chính sách cho phép giao tách theo kiện với COD trên bảng. Người đứng tên là chị Lan. Tại lần giao `LG-01`, chị Lan có chỉ định `UQ-18`, phiên bản 1, cho anh Minh ở quầy lễ tân nhận **K01** từ 09:00 đến trước 12:00 tại chính quầy đã thỏa thuận. Chỉ định đến từ kênh đã xác thực và người cấp có quyền cho nhận thay trong phạm vi này.

K02 có điều kiện nhận đích danh chị Lan, không áp dụng chỉ định nhận thay. POD được yêu cầu riêng cho từng kiện. Không được đổi điểm giao. Các điều kiện này là dữ liệu đầu bài, không phải chính sách chung của ngành.

### 12.2. Diễn biến và quyết định

| Sự kiện | Nhận định nghiệp vụ | Kết quả cần ghi |
|---|---|---|
| 10:10, tài xế quét K01 tại quầy | Mới xác nhận có kiện ở điểm giao | Chưa đóng giao |
| Anh Minh được xác minh đúng chỉ định UQ-18 còn hiệu lực | Đạt điều kiện quyền nhận K01 | Ghi căn cứ và phiên bản |
| Anh Minh trả 650.000 đồng, hoàn tất xác nhận nhận K01 | Đạt COD và bằng chứng theo chính sách | Bàn giao K01, ghi POD và khoản thu 650.000 đồng |
| Tài xế quét lại K01 để kiểm tra | Không có bàn giao mới | Không tăng số kiện hoặc COD |
| Anh Minh đề nghị nhận luôn K02 và trả thêm 350.000 đồng | Có khả năng trả tiền nhưng không có quyền nhận K02 | Chưa bàn giao, không thu thêm cho K02 theo luồng này |
| Chị Lan không có mặt | Không đáp ứng điều kiện nhận đích danh K02 | K02 chưa giao, tài xế tiếp tục giữ theo thực tế |

Kết quả cuối `LG-01`:

- K01 đã giao cho anh Minh, có căn cứ UQ-18 và POD riêng.
- K02 chưa giao do người có quyền nhận không có mặt; không gán lỗi “thiếu tiền”.
- Lần giao đạt một phần, vận đơn và đơn hàng chưa giao đủ.
- COD đã thu là 650.000 đồng; COD chưa thu còn 350.000 đồng. Việc nộp 650.000 đồng về đơn vị tiếp tục theo bảng kê riêng.

Ở lần giao `LG-02`, nếu chị Lan trực tiếp nhận K02 và các điều kiện đều đạt, ghi POD mới và thu 350.000 đồng cho K02. Tổng thu của hai lần là 1.000.000 đồng. Không chuyển khoản thu của LG-01 sang LG-02 hoặc sửa người nhận K01 thành chị Lan chỉ vì đơn đã hoàn tất.

### 12.3. Biến thể cần phân tích

Nếu anh Minh chỉ trả 600.000 đồng ở LG-01, chưa đạt điều kiện COD của K01. Trước khi trao hàng phải dừng; nếu đã nhận tiền vào quy trình, lưu số thực nhận và xử lý khoản này theo quy định tiền đang giữ hoặc hoàn trả, không tự giảm số phải thu còn 600.000 đồng.

Nếu tài xế đã trao K01 dù chỉ thu 600.000 đồng, cần ghi sự cố thiếu 50.000 đồng và thực tế K01 đã bàn giao, không báo “khách chưa nhận”. Phần thiếu K01 không được âm thầm cộng vào 350.000 đồng của K02 để lần sau thu 400.000 đồng khi chưa có quyết định xử lý hợp lệ và thông tin rõ ràng cho bên liên quan.

### 12.4. Hồ sơ kết quả đầu-cuối dùng để nghiệm thu

Để hoàn tất **nhánh giao đúng**, giả định tại LG-02 chị Lan trực tiếp nhận K02 tại điểm giao đã thỏa thuận, được xác minh hợp lệ, trả 350.000 đồng và có POD riêng. Cũng giả định tài xế sau đó nộp đủ hai khoản đã thu vào bảng kê `BK-01` và bộ phận đối soát xác nhận khớp. Đây là phần tiếp diễn của nhánh giao đúng, không cộng với biến thể thiếu tiền ở mục 12.3.

| Hồ sơ đầu ra | Giá trị cần lưu trong sản phẩm mẫu | Điều kiện để nghiệm thu |
|---|---|---|
| Nhật ký K01, LG-01 | Sự kiện quét; xác minh UQ-18 phiên bản 1 trước khi trao; sự kiện bàn giao `BG-01` | Đúng anh Minh, đúng K01, đúng quầy, còn hiệu lực tại thời điểm trao; quét kiểm tra lại không tạo thêm BG-01 |
| POD K01 | `POD-01`, tham chiếu BG-01, VD-24017, K01, LG-01, anh Minh và UQ-18 phiên bản 1 | Có người giao, thời điểm thực tế, thời điểm tiếp nhận hệ thống và bằng chứng theo chính sách; không liệt kê K02 là đã nhận |
| Kết quả LG-01 | K01 đã bàn giao; K02 chưa bàn giao, tài xế còn giữ; kết quả một phần | Lý do K02 là chưa gặp người nhận đích danh; đơn DH-24017 và vận đơn VD-24017 chưa giao đủ |
| Khoản thu LG-01 | `TH-01`, K01, người thu là tài xế, người trả là anh Minh; phải thu và thực thu đều 650.000 đồng | Thu một lần dù BG-01 được gửi lại; chưa gán đã nộp chỉ từ việc đã thu |
| Nhật ký và POD K02, LG-02 | Xác minh chị Lan; bàn giao `BG-02`; `POD-02` cho K02, VD-24017, LG-02 | Có căn cứ nhận đích danh và bằng chứng riêng; không sao chép người nhận hay POD-01 |
| Khoản thu LG-02 | `TH-02`, K02, người thu là tài xế, người trả là chị Lan; phải thu và thực thu đều 350.000 đồng | Không chuyển TH-01 sang LG-02; TH-02 không thu lại phần K01 |
| Tổng hợp và đối soát | LG-02 giao thành công K02; cả hai kiện đã giao; DH-24017 và VD-24017 giao đủ; BK-01 tham chiếu TH-01 và TH-02 | Tổng thu 1.000.000 đồng, nộp được xác nhận 1.000.000 đồng, lệch 0 đồng; giữ lịch sử LG-01 một phần |

Mỗi bản ghi liên quan phải truy được người thao tác và căn cứ thay đổi. Các mã BG, POD, TH và BK trên là mã giả lập để nối hồ sơ, không phải định dạng bắt buộc của doanh nghiệp.

### 12.5. Ba quyết định thiết kế và lý do

1. **Cấp quyền và ghi POD theo kiện:** UQ-18 chỉ mở quyền cho K01, còn POD-02 thuộc lần bàn giao K02. Cách này ngăn một chữ ký lễ tân làm đóng nhầm toàn vận đơn khi vẫn còn kiện trên xe.
2. **Tách nhật ký sự kiện khỏi trạng thái tổng hợp:** BG-01 là căn cứ bàn giao ổn định, còn LG-01 vẫn giữ kết quả một phần dù LG-02 đã xong. Nhờ vậy có thể tiếp nhận quét muộn hoặc gửi lại mà không lùi trạng thái và vẫn giải thích được diễn biến khi có tranh chấp.
3. **Tách thu COD, nộp tiền và quyền nhận:** TH-01/TH-02 chứng minh tiền thực thu cho từng kiện; BK-01 chứng minh bước nộp đã đối soát. Nhờ đó người trả thay không được tự cấp quyền nhận và thiếu tiền không bị che bằng sửa POD hoặc sửa số phải thu.

Trường hợp biên cần thử trên bộ hồ sơ này: nếu BG-01 gửi lại ba lần thì chỉ có một bàn giao K01 và một TH-01; nếu quyền nhận hết hạn trước khi trao thì không tạo kết quả bàn giao hợp lệ. Nếu thực tế đã trao thiếu COD, dùng nhánh sự cố ở mục 12.3 thay cho kết quả “lệch 0 đồng”, không trộn hai nhánh.

## 13. Tiêu chí nghiệm thu mẫu

Các tiêu chí sau tập trung vào kết quả vận hành và bằng chứng, không chỉ kiểm tra thông báo trên giao diện.

### AC-01: Người nhận thay đúng phạm vi

**Cho trước:** UQ-18 đang hiệu lực, áp dụng K01, đúng điểm giao; anh Minh được xác minh và các điều kiện khác đã đạt.

**Khi:** tài xế bàn giao K01.

**Thì:** K01 được ghi đã giao cho anh Minh; POD liên kết LG-01, UQ-18 phiên bản 1 và khoản COD 650.000 đồng. K02 không đổi thành đã giao.

### AC-02: Trả đủ tiền nhưng không có quyền nhận

**Cho trước:** K02 chỉ giao đích danh chị Lan.

**Khi:** anh Minh đề nghị trả đủ COD để nhận K02.

**Thì:** không cho hoàn tất bàn giao K02 chỉ dựa vào thanh toán; có lý do dừng đúng quyền nhận và không tạo POD mang tên chị Lan.

### AC-03: Chỉ định đã hết hiệu lực

**Cho trước:** UQ-18 hết hiệu lực lúc 12:00, chưa có bàn giao K01.

**Khi:** tài xế xác minh chỉ định lúc 12:05.

**Thì:** phiên bản đó không đủ điều kiện; một lần kiểm tra lúc 11:50 không được dùng để cho phép giao lúc 12:05. Yêu cầu gia hạn phải qua chủ thể và quy trình hợp lệ.

### AC-04: Quét trùng và gửi lại POD

**Cho trước:** K01 đã được ghi nhận thành công với một mã sự kiện bàn giao.

**Khi:** tài xế quét lại K01 hoặc thiết bị gửi lại đúng mã sự kiện do chưa nhận phản hồi.

**Thì:** số kiện đã giao vẫn là một, COD đã thu vẫn là 650.000 đồng, không tạo thêm khoản thu hay lần sử dụng quyền nhận.

### AC-05: Dữ liệu đến sai thứ tự

**Cho trước:** POD hợp lệ của K01 đã được chấp nhận.

**Khi:** sự kiện quét đến điểm giao xảy ra trước POD nhưng đến hệ thống sau.

**Thì:** lưu được sự kiện và hai mốc thời gian; K01 không quay lại đang giao. Nếu sự kiện thuộc lần giao khác, không gộp vào LG-01 một cách ngầm định.

### AC-06: Mất mạng trước xác minh bắt buộc

**Cho trước:** chính sách yêu cầu kiểm tra quyền nhận trực tuyến, tài xế chưa hoàn tất kiểm tra.

**Khi:** mất kết nối tại quầy.

**Thì:** không đóng giao hoặc trao hàng dựa trên dữ liệu cũ; ghi được nguyên nhân chưa thực hiện và kiện vẫn thuộc tài xế. Không gán khách vắng mặt.

### AC-07: Mất mạng sau khi đã trao hàng đúng quy trình

**Cho trước:** quyền nhận, tiền và bằng chứng đã được hoàn tất hợp lệ tại thời điểm trao K01, nhưng việc gửi sự kiện thất bại.

**Khi:** thiết bị kết nối lại và gửi sự kiện.

**Thì:** không yêu cầu trao hàng hoặc thu 650.000 đồng lần nữa; nhận lại cùng mã sự kiện không tạo bản ghi kép; mọi xung đột với chỉ định hoặc lịch sử phải được đưa ra xử lý, không tự ghi đè.

### AC-08: Giao một phần với số liệu đối soát

**Cho trước:** chỉ K01 đủ điều kiện và đã bàn giao.

**Khi:** tài xế kết thúc LG-01.

**Thì:** kết quả là giao một phần, COD đã thu 650.000 đồng, chưa thu 350.000 đồng; POD không liệt kê K02 là đã nhận; xác định được người đang giữ K02 và việc nộp tiền K01 theo bảng kê riêng.

### AC-09: Thiếu COD nhưng hàng đã bị trao

**Cho trước:** COD K01 phải thu 650.000 đồng, thực thu 600.000 đồng, hàng thực tế đã trao.

**Khi:** đối soát phát hiện chênh lệch.

**Thì:** ghi thiếu 50.000 đồng, giữ dữ liệu thực thu và POD, mở sự cố theo người chịu trách nhiệm; không tự sửa số phải thu, không giấu sự cố bằng trạng thái chưa giao và không tự cộng phần thiếu vào K02.

### AC-10: Hai người nhận cho cùng một kiện

**Cho trước:** hệ thống đã có POD K01 cho anh Minh.

**Khi:** nhận thêm một sự kiện khác mã báo K01 được giao cho người khác.

**Thì:** phát hiện xung đột; không tính thành hai kiện đã giao hoặc hai khoản COD; giữ bằng chứng cả hai sự kiện để xác minh, không chọn bản đến sau làm sự thật mặc định.

## Lỗi thường gặp và cách sửa

| Lỗi và biểu hiện sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Đồng nhất đúng địa chỉ với đúng người nhận: gặp ai ở quầy cũng cho ký | Bỏ qua phạm vi quyền nhận, dễ giao nhầm người dù định vị đúng | Sai: “Có mặt tại quầy nên được nhận”. Đúng: đối chiếu người hoặc vai trò thực tế với chỉ định còn hiệu lực của đúng kiện; thiếu căn cứ thì dừng và xác minh qua kênh đăng ký |
| Cho người trả đủ COD nhận luôn kiện đích danh | Gộp người trả tiền với người được nhận, làm mất điều kiện của bên gửi | Tách hai vai trò và hai điều kiện. Với K02, anh Minh trả được 350.000 đồng vẫn không đủ quyền nhận thay chị Lan |
| Dùng ảnh chỉ định cũ hoặc OTP khác mục đích thay cho quyền hiện hành | Ảnh không phản ánh thu hồi/hết hạn; mã xác thực không tự mang phạm vi giao hàng | Kiểm tra phiên bản, thời hạn, phạm vi và kết quả xác minh đúng mục đích; mất kết nối khi bắt buộc kiểm tra thì dừng, không dùng ảnh để vượt kiểm soát |
| Đóng cả vận đơn từ một lần quét hoặc POD của một kiện | Gộp đơn hàng, vận đơn và kiện; điều phối không biết còn hàng trên xe | Ghi kết quả K01/K02 riêng rồi tổng hợp. Chỉ có POD K01 thì LG-01 một phần, K02 còn người giữ và lý do chưa giao |
| Tính ba lần thu khi cùng sự kiện gửi lại, hoặc cho quét cũ làm lùi trạng thái | Nhầm số thông điệp nhận được với số bàn giao thực tế; thiếu đối chiếu mã sự kiện và lần giao | Cùng BG-01 thì trả kết quả đã xử lý, không tăng COD. Quét xảy ra trước nhưng đến sau được lưu lịch sử, không ghi đè kết quả; khác mã mà xung đột cùng kiện thì chuyển xác minh |
| Ghi “khách vắng” khi mất mạng hoặc “tài xế còn giữ” sau khi hàng đã trao | Dùng một trạng thái để che lỗi kỹ thuật, làm sai tuyến giao lại và truy tìm hàng | Trước xác minh bắt buộc: chưa trao, lý do kỹ thuật. Sau trao hợp lệ: đã trao thực tế, chờ đồng bộ; giữ mã sự kiện để không giao hay thu lại |
| Sửa COD phải thu cho khớp thực thu, hoặc coi đã thu là đã nộp | Che chênh lệch và mất trách nhiệm tiền giữa khách, tài xế và đối soát | Giữ 650.000 đồng phải thu và 600.000 đồng thực thu, mở thiếu 50.000 đồng; chỉ ghi đã nộp khi có bảng kê được xác nhận, không chuyển phần thiếu sang K02 |

## Bài thực hành

Dùng dữ kiện giả lập DH-24017 ở mục 12.1: K01 có COD 650.000 đồng và UQ-18 cho anh Minh nhận từ 09:00 đến trước 12:00; K02 có COD 350.000 đồng, chỉ chị Lan được nhận. Dịch vụ cho giao tách theo kiện, yêu cầu kiểm tra quyền hiện hành trực tuyến, POD riêng và không đổi điểm giao. Mỗi bài dưới đây là một ca độc lập; không cộng dồn tiền hoặc sự kiện giữa các bài.

1. **Đối chiếu người nhận.** Lúc 10:30, một người mặc đồng phục lễ tân tự giới thiệu là bạn anh Minh, có mặt tại đúng quầy và muốn nhận K01. Người này biết tên chị Lan, đề nghị ký nhận và trả đủ 650.000 đồng. Hãy lập kết luận được/chưa được bàn giao, nêu căn cứ còn thiếu và kênh xác minh tiếp theo.
2. **Kiểm tra hiệu lực.** Lúc 12:05, anh Minh đưa ảnh chụp UQ-18 còn hiển thị “được nhận K01”; K01 chưa trao, chưa thu tiền, không có chỉ định mới. Hãy viết một tiêu chí Cho trước–Khi–Thì cho quyết định, lý do dừng và người còn giữ K01. Giải thích khác biệt giữa dữ liệu trong ảnh và quyền còn hiệu lực.
3. **Sự kiện trùng và đến muộn.** K01 đã giao hợp lệ cho anh Minh, thu đủ 650.000 đồng, K02 vẫn trên xe. Thiết bị gửi cùng mã BG-01 ba lần vì mất phản hồi; sau đó máy chủ nhận nhật ký quét cũ xảy ra trước bàn giao. Hãy ghi kết quả số kiện đã giao, COD đã thu, kết quả LG-01 và nguyên tắc xử lý hai loại thông điệp.
4. **Sự cố tiền sau bàn giao.** Trong ca riêng, K01 thực tế đã trao cho anh Minh nhưng tài xế chỉ thu 600.000 đồng; K02 vẫn trên xe. Hãy tính lệch COD K01, nêu ba thông tin không được sửa để che lệch và lập dòng kết quả gồm hàng đang ở đâu, tiền thực thu và việc cần chuyển đối soát.
5. **Thiết kế thay đổi quyền nhận.** Giả sử bên có thẩm quyền đã thay đổi hợp lệ điều kiện K02 sang cho chị Hà nhận tại chính địa chỉ, có phiên bản chỉ định mới, không còn yêu cầu nhận đích danh chị Lan. K02 chưa bàn giao, chưa thu tiền; K01 đã giao và có POD riêng. Hãy lập danh sách dữ liệu phải kiểm tra cho K02 và viết hai tiêu chí Cho trước–Khi–Thì: một nhánh đủ điều kiện, thu 350.000 đồng; một nhánh mất kết nối trước kiểm tra bắt buộc. Nêu có được dùng POD K01 để kết thúc K02 không.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Chưa đủ điều kiện bàn giao.** UQ-18 cấp cho anh Minh, không tự chuyển cho bạn hoặc đồng nghiệp. Còn thiếu căn cứ người thực tế được nhận K01. Tài xế giữ kiện, xác minh qua kênh đã đăng ký hoặc bộ phận có thẩm quyền để có chỉ định hợp lệ nếu chính sách cho phép; không dùng số mới do người lạ cung cấp làm căn cứ duy nhất. Đồng phục, biết tên khách và trả đủ tiền không cấp quyền nhận.
2. **Cho trước:** UQ-18 đã hết hiệu lực từ 12:00, K01 chưa trao/chưa thu và không có chỉ định mới. **Khi:** kiểm tra lúc 12:05. **Thì:** không bàn giao theo UQ-18, ghi lý do quyền nhận hết hiệu lực, K01 vẫn do tài xế giữ và COD chưa thu. Ảnh chỉ thể hiện dữ liệu tại lúc chụp, không gia hạn quyền hoặc chứng minh chưa thu hồi; cần căn cứ hiện hành được xác minh đúng quy trình.
3. **Một kiện đã giao, 650.000 đồng đã thu, LG-01 một phần; K02 vẫn chưa giao.** Ba thông điệp cùng BG-01 chỉ đại diện một bàn giao và một khoản thu. Nhật ký quét cũ được lưu kèm thời điểm xảy ra/tiếp nhận và đúng LG-01, không làm K01 quay về đang giao. Lý do là kết quả phải theo sự kiện nghiệp vụ và căn cứ, không theo số lần gửi hoặc thứ tự máy chủ nhận.
4. **Thiếu 50.000 đồng: 650.000 − 600.000.** Không sửa số phải thu 650.000 đồng, số thực thu 600.000 đồng hoặc thực tế/người nhận đã bàn giao. Dòng kết quả: K01 đã ở anh Minh, có sự cố thiếu COD; K02 tài xế còn giữ, chưa giao; tài xế thực thu 600.000 đồng cần đưa vào đối soát theo quy trình. Mở sự cố có người xử lý, giữ bằng chứng gốc; không tự đổi COD K02 từ 350.000 thành 400.000 đồng vì đó là một nghĩa vụ khác chưa được duyệt điều chỉnh.
5. **Dữ liệu cần kiểm:** chủ thể có quyền thay đổi và phê duyệt, mã/phiên bản mới thay thế điều kiện cũ hợp lệ, phạm vi K02, chị Hà, đúng điểm giao, hiệu lực/thu hồi, lần giao hiện tại, không có lệnh giữ hàng, COD 350.000 đồng và yêu cầu xác minh/POD. **Nhánh đạt:** Cho trước các kiểm tra đều đạt và chỉ định còn hiệu lực tại lúc trao; Khi chị Hà trả đủ 350.000 đồng, hoàn tất xác nhận và nhận K02; Thì ghi bàn giao K02, POD mới cho chị Hà và khoản thu 350.000 đồng của đúng lần giao, không sửa POD K01. **Nhánh mất mạng:** Cho trước chưa kiểm tra quyền hiện hành và không có cơ chế ngoại tuyến được duyệt; Khi mất kết nối; Thì chưa trao K02, COD chưa thu theo luồng này, ghi lý do kỹ thuật và tài xế còn giữ kiện. Không dùng POD K01 vì nó chứng minh một người nhận, kiện và thời điểm bàn giao khác.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cần ghi người nhận thực tế bên cạnh người đứng tên trên vận đơn?
2. Khác biệt giữa chứng minh một người đã ký nhận và chứng minh người đó có quyền nhận là gì?
3. Một chỉ định cho nhiều kiện có bị dùng hết ngay khi một kiện đã được nhận không?
4. OTP xác nhận đổi số điện thoại có thể dùng làm bằng chứng đủ điều kiện bàn giao không? Vì sao?
5. Nếu quầy lễ tân chỉ là nơi trung chuyển nội bộ, BA phải chốt điều gì trước khi coi đó là điểm kết thúc giao hàng?
6. Vì sao chỉ giữ thời điểm máy chủ nhận dữ liệu là chưa đủ để giải thích tranh chấp về thu hồi quyền nhận?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Người đứng tên là đối tượng được chỉ định trên hồ sơ, còn người thực tế là người trực tiếp cầm kiện. Ghi riêng giúp xác định ai đã nhận, theo căn cứ nào và có đúng phạm vi hay không; đổi tên người thực tế cho trùng nhãn sẽ làm sai POD khi nhận thay hợp lệ.
2. Chữ ký có thể là một bằng chứng của hành vi nhận nhưng không tự chứng minh thẩm quyền. Quyền phải đối chiếu nguồn chỉ định, người hoặc vai trò, kiện, điểm giao, hiệu lực và giới hạn dịch vụ; người ký ngoài phạm vi vẫn là một sự cố cần xử lý.
3. Không mặc định. Nếu được nhận tách, theo dõi sử dụng theo từng kiện và kiểm tra lại hiệu lực trước lần nhận tiếp; nếu chỉ định yêu cầu nhận toàn bộ cùng lúc thì không được tách. Cách tiêu thụ quyền phải là điều kiện đã chốt, không suy từ số lần ký.
4. Không. Mục đích xác nhận đổi số khác với việc cho nhận kiện, nên kết quả đó không thay thế kiểm tra quyền và bằng chứng bàn giao. Chỉ lưu tham chiếu kết quả xác minh giao hàng đúng phạm vi theo chính sách, không ghi mã bí mật vào POD.
5. Phải chốt thỏa thuận điểm bàn giao được chấp nhận, chủ thể/vai trò tại quầy được nhận, bằng chứng, trách nhiệm lưu giữ và thời điểm trách nhiệm vận chuyển kết thúc. Nếu quầy chỉ giữ hộ trước điểm giao cuối thì một trạng thái “đã giao cuối cùng” có thể che mất chặng còn thiếu.
6. Thông điệp có thể đến muộn hoặc sai thứ tự, trong khi hiệu lực quyền phải xét tại lúc bàn giao. Cần cả thời điểm thực tế, thời điểm tiếp nhận, phiên bản đã kiểm tra và căn cứ tin cậy của chúng; khi đồng hồ hoặc lịch sử mâu thuẫn phải chuyển xác minh, không chọn bản đến sau làm sự thật mặc định.

</details>

## 14. Câu hỏi BA cần chốt trước khi triển khai

- Ai có quyền đặt và thay đổi điều kiện nhận hàng? Quyền của bên gửi và người nhận được giới hạn theo dịch vụ ra sao?
- Đơn vị cấp quyền nhỏ nhất là kiện, vận đơn hay toàn bộ đơn? Có được giao tách không?
- Điểm giao tại tòa nhà là cổng, quầy tiếp nhận hay phòng của người nhận? Khi nào trách nhiệm vận chuyển kết thúc?
- Nhận thay cho cá nhân khác gì nhận tại bộ phận tiếp nhận của tổ chức?
- Khi người nhận và người thanh toán khác nhau, hệ thống có phân biệt được hai vai trò không?
- Một chỉ định được dùng nhiều lần cho các kiện khác nhau đến khi nào? Xử lý hết hạn, thu hồi và cấp lại ra sao?
- Chính sách yêu cầu bằng chứng nào cho từng dịch vụ? Ai được xem, sửa hoặc trích xuất bằng chứng, và dữ liệu được lưu bao lâu theo quy định áp dụng?
- Khi mất mạng, bước nào được tiếp tục, bước nào phải dừng? Ai chịu trách nhiệm giải quyết hàng đã trao nhưng dữ liệu bị xung đột?
- Chênh lệch COD được phát hiện và đối soát ở cấp nào? Ai được duyệt hoàn tiền, thu bổ sung hoặc điều chỉnh?
- Có thể giải thích một ca giao nhầm bằng nhật ký kiện, POD, chỉ định và bảng kê COD mà không dựa vào trí nhớ của tài xế không?

## Checklist nghiệm thu

- [ ] Ma trận quyền nhận chỉ rõ người hoặc vai trò, kiện áp dụng, nguồn cấp quyền và người có quyền sửa/thu hồi; không suy quyền từ người trả tiền.
- [ ] Điểm bàn giao được chấp nhận và thời điểm kết thúc trách nhiệm được xác nhận cho quầy lễ tân, bảo vệ hoặc căn hộ theo đúng dịch vụ.
- [ ] Kiểm thử chỉ định hết hạn, bị thu hồi và phiên bản xung đột; chỉ định cũ không được dùng để bàn giao mới hoặc hợp thức hóa giao nhầm.
- [ ] Với mỗi kiện đã bàn giao, nối được mã kiện, vận đơn, lần giao, người nhận thực tế, căn cứ quyền và POD; kiện chưa giao có lý do cùng người đang giữ.
- [ ] Ca chỉ giao K01 cho kết quả LG-01 một phần, thu 650.000 đồng và K02 chưa giao/chưa thu 350.000 đồng; không tự đóng đủ đơn hoặc vận đơn.
- [ ] Gửi lại cùng mã bàn giao ba lần vẫn chỉ có một bàn giao và một khoản thu; hai mã khác nhau báo hai người nhận cho cùng kiện được đưa vào xử lý xung đột.
- [ ] Sự kiện quét cũ đến sau POD được giữ cả thời điểm xảy ra/tiếp nhận và đúng lần giao; không làm lùi trạng thái đã xác lập hợp lệ.
- [ ] Mất mạng trước bước xác minh bắt buộc thì chưa trao hàng, ghi lý do kỹ thuật; mất mạng khi gửi kết quả sau trao hợp lệ thì giữ thực tế đã trao và không thu/giao lại.
- [ ] Ca thực thu 600.000 đồng cho K01 phải thu 650.000 đồng mở chênh lệch 50.000 đồng, giữ POD và số gốc; không tự cộng thiếu vào K02.
- [ ] Khoản đã thu và khoản đã nộp có tham chiếu bảng kê riêng; chỉ xác nhận đối soát khớp khi có bằng chứng nộp và người có trách nhiệm xác nhận.
- [ ] POD chỉ thu dữ liệu cần thiết theo dịch vụ, không chứa mã OTP bí mật hoặc ảnh giấy tờ ngoài nhu cầu; chốt quyền xem, thời hạn lưu và dấu vết sửa/điều chỉnh.
- [ ] Luồng dừng và sự cố có đầu mối xử lý rõ, không giả chữ ký, xóa bằng chứng hay sửa lùi hiệu lực để che bàn giao sai.

## 15. Tổng kết

Quyền nhận hàng phải gắn với **người thực tế, kiện cụ thể, điểm giao, thời hạn và nguồn chỉ định hợp lệ**. Địa chỉ đúng, chữ ký, OTP hay thanh toán chỉ là từng mảnh chứng cứ; chúng không tự thay thế toàn bộ quyết định bàn giao.

Một mô hình nghiệp vụ tốt giúp tài xế biết rõ khi nào được trao hàng, giúp điều phối biết kiện chưa giao đang ở đâu, và giúp đối soát nối được quyền nhận với POD và COD. Giao một phần, quét trùng, dữ liệu đến muộn hoặc mất mạng không được làm hệ thống đánh mất sự thật về ai đã nhận kiện nào và ai đang giữ tiền.

## Tài liệu tham khảo

Các liên kết dưới đây trỏ tới trang chính thức để tra cứu theo tên tài liệu/chủ đề; điều kiện thực tế phải kiểm tra theo quốc gia, sản phẩm và hợp đồng áp dụng. Không dùng chính sách của một hãng làm quy định chung cho toàn ngành hoặc thay cho chính sách mẫu đã nêu trong bài.

1. [Universal Postal Union (UPU)](https://www.upu.int/) — Tra cứu *Convention Manual* và quy định nghiệp vụ phát bưu gửi, người được phép tiếp nhận, chữ ký và trách nhiệm khi phát để đối chiếu phạm vi quyền nhận của dịch vụ bưu chính.
2. [FedEx](https://www.fedex.com/) — Tra cứu chủ đề *Delivery signature options* và thông tin nhận hàng tại điểm dịch vụ để so sánh yêu cầu người ký, nhận thay và bằng chứng theo từng lựa chọn dịch vụ.
3. [UPS](https://www.ups.com/) — Tra cứu các chủ đề chữ ký khi giao, bằng chứng giao hàng và nhận tại *UPS Access Point* để đặt câu hỏi về người được nhận, điểm giao và chứng cứ cần kiểm tra.
4. [GS1 — EPCIS](https://www.gs1.org/standards/epcis) — Tra cứu mô hình sự kiện truy xuất hàng hóa và ngữ cảnh thời gian, địa điểm để thiết kế nhật ký hỗ trợ chứng minh lần bàn giao; EPCIS không tự quyết định ai có quyền nhận hay COD đã được nộp.
