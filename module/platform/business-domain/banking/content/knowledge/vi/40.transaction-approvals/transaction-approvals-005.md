# Không cho cùng một người thực hiện các vai trò bị xung đột

Phê duyệt giao dịch ngân hàng phải bảo đảm người tạo yêu cầu, người kiểm tra, người quyết định cấp quyền và người thực hiện thanh toán không thể tự tạo rồi tự xác nhận một giao dịch có rủi ro cho ngân hàng hoặc khách hàng. Nguyên tắc phân tách nhiệm vụ (segregation of duties) yêu cầu các vai trò có khả năng kiểm soát lẫn nhau được giao cho những cá nhân khác nhau theo mức rủi ro và thẩm quyền.

Một giao dịch có thể đi qua nhiều vai trò: người lập (maker), người kiểm tra (checker), người phê duyệt (approver) và người giải phóng/thực hiện (releaser). Tên vai trò có thể khác theo ngân hàng hoặc sản phẩm, nhưng phải xác định rõ ai tạo dữ liệu, ai xác minh, ai chấp thuận nghĩa vụ và ai cho phép ghi sổ/chuyển tiền. Một người có thể giữ nhiều quyền trong tổ chức, nhưng không được dùng các quyền xung đột trên cùng một giao dịch hoặc cùng một thay đổi nghiệp vụ.

Mục tiêu kiểm soát là:

- Không để người tạo lệnh tự phê duyệt lệnh của mình.
- Không để người tự thay đổi người thụ hưởng, tài khoản nhận, hạn mức hoặc điều kiện giao dịch rồi tự xác nhận thay đổi đó.
- Bảo đảm số lượng và cấp bậc người duyệt phù hợp với số tiền, loại giao dịch, rủi ro và hạn mức.
- Chỉ ghi Nợ, ghi Có hoặc sử dụng hạn mức khi giao dịch đã đạt đủ phê duyệt và điều kiện thực hiện.
- Lưu dấu vết ai đã làm gì, vào thời điểm nào, trên phiên bản dữ liệu nào.
- Phân biệt một yêu cầu bị gửi lại với hai giao dịch độc lập được khách hàng chủ động xác nhận.

## 1. Các vai trò trong vòng đời giao dịch

| Vai trò | Công việc chính | Quyền được phép | Giới hạn cần kiểm soát |
|---|---|---|---|
| Maker/người lập | Tạo lệnh, nhập người nhận, số tiền, tài khoản nguồn, ngày giá trị và nội dung | Tạo mới, lưu nháp, gửi kiểm tra | Không tự kiểm tra hoặc phê duyệt lệnh do mình tạo |
| Checker/người kiểm tra | Kiểm tra hồ sơ, tài khoản, người thụ hưởng, số tiền, mục đích, chứng từ và điều kiện | Xác nhận dữ liệu đúng hoặc trả lại để sửa | Không sửa thay maker rồi tự xác nhận; không tự phê duyệt nếu chính sách yêu cầu vai trò độc lập |
| Approver/người phê duyệt | Quyết định giao dịch có được phép thực hiện theo hạn mức và thẩm quyền hay không | Chấp thuận, từ chối, yêu cầu bổ sung hoặc chuyển cấp | Không phê duyệt giao dịch do mình lập/kiểm tra; không vượt thẩm quyền |
| Co-approver/người đồng phê duyệt | Cùng chấp thuận giao dịch theo cơ chế hai người hoặc quorum | Phê duyệt độc lập trong phạm vi được giao | Phải là cá nhân khác với các approver đã tham gia; không dùng chung tài khoản |
| Releaser/người giải phóng | Xác nhận giao dịch đủ điều kiện để gửi đi/ghi sổ sau khi đã được duyệt | Giải phóng lệnh, file thanh toán hoặc lô giao dịch | Không tự giải phóng giao dịch do mình lập; có thể cần độc lập với approver theo mức rủi ro |
| Người quản lý dữ liệu gốc | Tạo/sửa người thụ hưởng, tài khoản, thông tin định tuyến hoặc mẫu thanh toán | Quản lý dữ liệu gốc theo phạm vi | Không tự duyệt giao dịch đầu tiên sử dụng dữ liệu vừa thay đổi nếu chính sách yêu cầu kiểm soát độc lập |
| Người quản lý hạn mức/quyền | Cấp hoặc điều chỉnh quyền, hạn mức, ma trận phê duyệt | Thay đổi quyền theo phê duyệt được giao | Không tự phê duyệt giao dịch phát sinh từ quyền/hạn mức mình vừa cấp nếu có xung đột |
| Người đối soát | Đối chiếu lệnh, bút toán, clearing và kết quả đối tác | Xác nhận khớp hoặc mở ngoại lệ | Không tự tạo và tự đóng ngoại lệ do chính mình gây ra nếu cần kiểm soát độc lập |
| Quản trị hệ thống | Quản lý cấu hình kỹ thuật và tài khoản truy cập | Thực hiện quyền quản trị theo quy trình | Không mặc nhiên có quyền nghiệp vụ để phê duyệt hoặc sửa bút toán |

Tên vai trò trong từng ngân hàng có thể khác. Điều quan trọng là trách nhiệm và xung đột phải được định nghĩa rõ trong ma trận quyền, không chỉ dựa trên chức danh hoặc phòng ban.

## 2. Phân biệt quyền của ngân hàng và quyền ký của khách hàng

Một giao dịch doanh nghiệp có thể có hai lớp phê duyệt:

1. **Phê duyệt của khách hàng:** người lập lệnh và các người ký/đại diện được doanh nghiệp ủy quyền xác nhận chỉ thị thanh toán theo mandate của khách hàng.
2. **Phê duyệt nội bộ ngân hàng:** nhân viên ngân hàng kiểm tra và chấp thuận xử lý giao dịch theo quy định, hạn mức, kiểm soát rủi ro và nghĩa vụ của ngân hàng.

Hai lớp này không thay thế cho nhau. Việc khách hàng đã đủ hai chữ ký không có nghĩa ngân hàng bỏ qua kiểm tra hạn mức, số dư, phong tỏa hoặc kiểm soát tuân thủ. Ngược lại, nhân viên ngân hàng đã phê duyệt nội bộ cũng không thể thay chữ ký/ủy quyền còn thiếu của khách hàng.

Ví dụ doanh nghiệp yêu cầu hai người ký trên lệnh chuyển tiền. Người lập phía doanh nghiệp tạo lệnh; hai người ký phía doanh nghiệp xác nhận; ngân hàng tiếp nhận rồi thực hiện kiểm tra nội bộ. Maker/checker/approver/releaser phía ngân hàng phải được nhận diện riêng trong hồ sơ.

## 3. Khi nào hai vai trò bị xung đột?

Xung đột xảy ra khi cùng một cá nhân có thể tự tạo, tự xác minh, tự chấp thuận hoặc tự hoàn tất một nghĩa vụ mà lẽ ra cần một người độc lập kiểm soát. Không chỉ xét tên tài khoản đăng nhập; phải xác định cùng một cá nhân, kể cả khi người đó dùng nhiều user ID hoặc được cấp quyền qua nhiều nhóm.

### 3.1. Ma trận xung đột tham chiếu

Ma trận dưới đây là cấu hình kiểm soát tham chiếu. Chính sách ngân hàng có thể tách chặt hơn hoặc cho phép kết hợp một số vai trò ở giao dịch rủi ro thấp, nhưng mọi ngoại lệ phải được phê duyệt và ghi rõ phạm vi.

| Cặp vai trò trên cùng giao dịch/thay đổi | Mức xung đột mặc định | Quy tắc |
|---|---|---|
| Maker – Checker | Xung đột | Người tạo không tự xác minh dữ liệu mình vừa nhập |
| Maker – Approver | Xung đột nghiêm trọng | Người tạo không tự phê duyệt lệnh |
| Maker – Co-approver | Xung đột nghiêm trọng | Người tạo không được tính là một người duyệt độc lập |
| Maker – Releaser | Xung đột | Người tạo không tự giải phóng lệnh để thực hiện |
| Checker – Approver | Tách riêng với giao dịch rủi ro cao | Có thể kết hợp chỉ khi chính sách cho phép rõ với mức rủi ro thấp; không được mặc định |
| Approver 1 – Approver 2 | Xung đột | Hai chữ ký/quorum phải đến từ hai cá nhân khác nhau |
| Approver – Releaser | Tùy chính sách, tách riêng ở giao dịch trọng yếu | Nếu cần kiểm soát độc lập sau phê duyệt, approver không tự giải phóng |
| Người tạo người thụ hưởng – Người duyệt thanh toán đầu tiên | Xung đột theo chính sách kiểm soát người nhận mới | Cần người độc lập kiểm tra thông tin nhận và xác nhận lần đầu |
| Người thay đổi hạn mức – Người phê duyệt giao dịch dùng hạn mức đó | Xung đột theo phạm vi | Người cấp quyền không tự phê duyệt việc sử dụng quyền vừa cấp nếu có rủi ro tự kiểm soát |
| Người tạo điều chỉnh – Người duyệt điều chỉnh | Xung đột | Không tự duyệt điều chỉnh số dư, lãi, phí hoặc trạng thái |
| Người lập ngoại lệ đối soát – Người đóng ngoại lệ | Xung đột khi cần kiểm soát độc lập | Người gây ra hoặc tự xử lý sai lệch không tự xác nhận kết quả cuối cùng |

Một cá nhân có thể là maker của giao dịch A và approver của giao dịch B nếu hai giao dịch độc lập, quyền được cấp hợp lệ và không có xung đột khác. Kiểm soát tập trung vào cùng giao dịch, cùng dữ liệu gốc hoặc cùng quyết định có liên quan.

### 3.2. Không dùng nhiều tài khoản để né phân tách nhiệm vụ

Nếu một nhân viên dùng user ID cá nhân để tạo lệnh và một user ID khác để phê duyệt, hệ thống vẫn phải nhận diện đó là cùng người. Không được coi hai tài khoản là hai người độc lập chỉ vì tên đăng nhập khác nhau.

Không chia sẻ tài khoản chung cho nhóm maker hoặc nhóm approver nếu cần xác định trách nhiệm từng cá nhân. Chữ ký phê duyệt phải gắn với danh tính đã xác thực, quyền đang hiệu lực và thời điểm thực hiện.

## 4. Xác định ma trận thẩm quyền phê duyệt

Ma trận thẩm quyền cần chỉ rõ điều kiện nào quyết định cấp phê duyệt. Không nên chỉ dùng một ngưỡng tiền duy nhất cho mọi sản phẩm.

Các yếu tố thường cần xét:

- Loại giao dịch: chuyển khoản nội bộ, liên ngân hàng, quốc tế, thanh toán thẻ, giải ngân, thu nợ, phát hành L/C hoặc điều chỉnh tài khoản.
- Số tiền và đồng tiền; quy tắc quy đổi ngoại tệ khi so ngưỡng.
- Tài khoản nguồn, loại tài khoản, số dư khả dụng và tình trạng phong tỏa.
- Người thụ hưởng mới/cũ, quốc gia, ngân hàng nhận và mức độ rủi ro.
- Khách hàng cá nhân/doanh nghiệp, phân khúc và mandate ký.
- Kênh giao dịch: ứng dụng, Internet Banking, quầy, file lương hoặc kênh đối tác.
- Mục đích thanh toán, loại hàng hóa/dịch vụ và chứng từ hỗ trợ.
- Giao dịch có dùng thấu chi, hạn mức tín dụng hoặc tài sản bảo đảm hay không.
- Giao dịch ngoại lệ: vượt ngưỡng, ngoài giờ, ngày nghỉ, sửa người nhận, sửa số tiền hoặc ngày giá trị.

### 4.1. Ví dụ ma trận ngưỡng

Các mức dưới đây chỉ là ví dụ minh họa để giải thích cách áp dụng, không phải ngưỡng bắt buộc cho mọi ngân hàng:

| Giá trị giao dịch quy đổi | Vai trò tối thiểu | Điều kiện |
|---|---|---|
| Đến 100 triệu VND | Maker + Checker độc lập | Số dư và hạn mức đủ, người nhận đã xác thực |
| Trên 100 đến 1 tỷ VND | Maker + Checker + 1 Approver | Approver thuộc cấp có thẩm quyền |
| Trên 1 đến 5 tỷ VND | Maker + Checker + 2 Approver độc lập | Hai approver khác cá nhân và đủ hạn mức |
| Trên 5 tỷ VND | Maker + Checker + 2 Approver cấp cao + Releaser độc lập | Có thể yêu cầu kiểm tra bổ sung theo khách hàng/sản phẩm |
| Ngoại lệ rủi ro cao ở bất kỳ giá trị nào | Cấp phê duyệt theo loại rủi ro | Không hạ cấp chỉ vì số tiền thấp |

Ngân hàng phải quy định cách quy đổi ngoại tệ, thời điểm lấy tỷ giá, cách tính phí và cách xử lý giao dịch theo lô. Nếu ngưỡng tính trên tổng số tiền khách hàng phải trả, phải xác định rõ có bao gồm phí và chênh lệch tỷ giá hay không.

### 4.2. Không chia nhỏ giao dịch để né ngưỡng

Nếu một chỉ thị thương mại hoặc một nghĩa vụ được tách thành nhiều lệnh gần nhau, ngân hàng cần xác định có phải một giao dịch kinh tế liên quan hay nhiều giao dịch độc lập. Việc chia nhỏ có thể là hợp lệ, ví dụ trả nhiều đợt theo hợp đồng; nhưng không được dùng để né ngưỡng phê duyệt.

Các tiêu chí tổng hợp có thể gồm:

- Cùng khách hàng và tài khoản nguồn.
- Cùng người thụ hưởng hoặc nhóm người thụ hưởng liên quan.
- Cùng hợp đồng, hóa đơn, bảng lương hoặc mục đích thanh toán.
- Cùng phiên tạo lệnh hoặc cùng file thanh toán.
- Khoảng thời gian gần nhau theo chính sách.
- Tổng giá trị lũy kế trong ngày/kỳ và hạn mức khách hàng.

Nếu tổng nghĩa vụ liên quan vượt ngưỡng, áp dụng cấp phê duyệt theo tổng giá trị hoặc theo quy tắc chống chia nhỏ đã được phê duyệt. Không gộp hai giao dịch độc lập chỉ vì cùng số tiền và cùng người nhận; phải có bằng chứng về mối liên hệ.

## 5. Quy trình phân tách nhiệm vụ trong một giao dịch

Một luồng tham chiếu:

1. **Maker tạo lệnh:** nhập tài khoản nguồn, người thụ hưởng, số tiền, đồng tiền, phí, ngày giá trị và mục đích.
2. **Kiểm tra điều kiện tự động:** xác thực tài khoản, số dư khả dụng, hạn mức, trạng thái phong tỏa, danh sách kiểm soát và các điều kiện sản phẩm.
3. **Checker xác minh:** kiểm tra hồ sơ và dữ liệu quan trọng, xác nhận lệnh có đủ điều kiện trình duyệt.
4. **Approver quyết định:** kiểm tra thẩm quyền, rủi ro, hạn mức và thông tin giao dịch; chấp thuận, từ chối hoặc yêu cầu bổ sung.
5. **Co-approver bổ sung:** tham gia nếu ngưỡng/quy tắc yêu cầu nhiều người duyệt.
6. **Releaser giải phóng:** kiểm tra lệnh vẫn đúng phiên bản đã duyệt và cho phép gửi đi/ghi sổ.
7. **Hệ thống thực hiện:** ghi nhận bút toán, chuyển tiền hoặc tạo nghĩa vụ theo sản phẩm.
8. **Đối soát:** kiểm tra kết quả với sổ tài khoản, clearing, ngân hàng nhận và trạng thái cuối.

~~~text
Maker
  |
  v
Kiểm tra điều kiện và giữ hạn mức (nếu chính sách quy định)
  |
  v
Checker độc lập
  |
  v
Approver theo ngưỡng
  |
  +---- Cần đồng duyệt? ---- Có ----> Approver thứ hai/Quorum
  |                                  |
  +----------------------------------+
  |
  v
Releaser độc lập (nếu yêu cầu)
  |
  v
Thực hiện và ghi sổ
  |
  v
Đối soát kết quả
~~~

Không phải giao dịch nào cũng cần đủ bốn vai trò. Điều kiện tối thiểu phải được cấu hình theo rủi ro, sản phẩm, số tiền và quy định. Tuy nhiên, một người không được đồng thời đảm nhiệm các vai trò xung đột đã được xác định cho giao dịch đó.

## 6. Trạng thái phê duyệt và tác động đến số dư

Phê duyệt là quyết định cho phép thực hiện; nó không đồng nghĩa tiền đã chuyển hoặc bút toán đã ghi sổ.

| Trạng thái | Ý nghĩa | Tác động số dư/hạn mức |
|---|---|---|
| Draft/Nháp | Maker đang nhập, chưa gửi | Không ghi Nợ; thường chưa giữ tiền |
| Pending checker | Đã gửi kiểm tra | Có thể giữ hạn mức/tiền theo chính sách; chưa ghi sổ giao dịch |
| Pending approval | Đã qua kiểm tra, chờ approver | Có thể giữ tiền hoặc hạn mức để tránh dùng vượt; chưa ghi Nợ chính thức |
| Partially approved | Đã có một số chữ ký nhưng chưa đủ quorum | Chưa được thực hiện; khoản giữ tiếp tục theo chính sách |
| Approved | Đủ phê duyệt theo ma trận | Được phép chuyển sang bước thực hiện; chưa mặc nhiên ghi Nợ |
| Pending release | Chờ người giải phóng | Duy trì giữ chỗ nếu còn hiệu lực; chưa gửi lệnh thanh toán cuối cùng |
| Executing/Submitted | Đã gửi đi hoặc đang ghi sổ | Trạng thái tiền cần theo dõi; có thể đã ghi Nợ hoặc đang clearing |
| Completed | Có bằng chứng hoàn tất theo kênh | Bút toán và trạng thái tiền đã được xác nhận |
| Rejected | Bị từ chối | Không thực hiện; giải phóng giữ chỗ nếu không còn nghĩa vụ khác |
| Cancelled | Đã hủy hợp lệ | Không thực hiện; giải phóng giữ chỗ sau khi xác nhận hủy |
| Expired | Hết thời hạn chờ phê duyệt/thực hiện | Không được tự thực hiện; giải phóng giữ chỗ theo quy tắc |
| Exception/Investigating | Kết quả thực hiện chưa rõ hoặc có sai lệch | Không gửi lại lệnh; giữ hồ sơ và đối soát trước khi điều chỉnh |

### 6.1. Khi nào giữ tiền?

Ngân hàng cần quy định thời điểm giữ tiền đối với lệnh đang chờ phê duyệt:

- Nếu giữ tiền ngay khi lệnh hợp lệ được gửi, số dư khả dụng giảm nhưng số dư sổ cái chưa giảm.
- Nếu không giữ tiền khi chờ duyệt, phải kiểm tra lại số dư và hạn mức ngay trước khi thực hiện; lệnh đã duyệt có thể bị từ chối thực hiện nếu điều kiện không còn đủ.
- Nếu lệnh hết hạn, bị từ chối hoặc hủy, khoản giữ phải được giải phóng khi đã xác nhận lệnh không thể thực hiện.
- Nếu lệnh đã gửi sang đối tác nhưng chưa rõ kết quả, không giải phóng giữ chỗ chỉ vì hết thời gian chờ phản hồi; phải xác minh giao dịch gốc.

Không dùng một quy tắc giữ tiền cho mọi sản phẩm. Lệnh chuyển tiền, thanh toán thẻ, giải ngân khoản vay và phát hành cam kết có cách giữ hạn mức khác nhau.

### 6.2. Hạn mức thanh toán và hạn mức tín dụng

Hạn mức giao dịch có thể gồm hạn mức theo ngày, theo kênh, theo người thụ hưởng, theo loại tiền hoặc theo sản phẩm. Hạn mức tín dụng có thể gồm dư nợ đã sử dụng, cam kết đã phát hành và phần đã được giữ cho giao dịch đang chờ.

Một cách biểu diễn tham chiếu:

\[
\text{Hạn mức còn khả dụng}
=\text{Hạn mức được duyệt}
-\text{Dư nợ/cam kết đã sử dụng}
-\text{Phần đã giữ cho giao dịch đang chờ}
\]

Chính sách phải xác định cách đo exposure, tỷ lệ chuyển đổi cam kết, tài sản bảo đảm và các hạn mức dùng chung. Không trừ cùng một khoản vừa ở phần cam kết đã sử dụng vừa ở phần giữ chỗ.

## 7. Phê duyệt phải gắn với đúng nội dung giao dịch

Một quyết định phê duyệt chỉ có hiệu lực đối với phiên bản dữ liệu đã được người duyệt xem xét. Các trường quan trọng gồm:

- Tài khoản nguồn và người thụ hưởng.
- Số tiền, đồng tiền và tỷ giá nếu có.
- Phí, thuế và tổng nghĩa vụ.
- Ngày giao dịch/ngày giá trị.
- Nội dung và mục đích thanh toán.
- Mã hợp đồng/hóa đơn/chứng từ.
- Kênh và loại giao dịch.
- Hạn mức được sử dụng và kết quả kiểm tra số dư.
- Tài liệu đính kèm và các ngoại lệ đã chấp thuận.

Nếu maker thay đổi tài khoản nhận, số tiền, đồng tiền, ngày giá trị, người thụ hưởng hoặc thông tin làm thay đổi rủi ro sau khi đã duyệt, phê duyệt cũ phải hết hiệu lực đối với phiên bản mới. Giao dịch quay lại bước kiểm tra/phê duyệt phù hợp.

Không cho phép sửa một trường trọng yếu rồi giữ nguyên chữ ký phê duyệt cũ. Lịch sử phải lưu phiên bản trước/sau và lý do thay đổi.

### 7.1. Thay đổi không trọng yếu

Một số trường mô tả có thể được sửa mà không làm thay đổi nghĩa vụ, ví dụ ghi chú nội bộ hoặc nhãn phân loại không ảnh hưởng người nhận, số tiền, phí, hạn mức hoặc mục đích. Ngân hàng phải định nghĩa danh sách trường không trọng yếu và lưu dấu vết; không để người dùng tự quyết định trường nào được bỏ qua phê duyệt.

### 7.2. Hết hạn phê duyệt

Quyết định phê duyệt có thể có thời hạn. Nếu lệnh chưa được giải phóng trong thời hạn, hệ thống phải xác định:

- Lệnh hết hiệu lực hoàn toàn hay chỉ cần phê duyệt lại.
- Giữ tiền/hạn mức được giải phóng vào thời điểm nào.
- Có cần kiểm tra lại số dư, hạn mức, người nhận và trạng thái tài khoản không.
- Có phải xin lại chữ ký khách hàng nếu nội dung hoặc thời hạn thanh toán đã thay đổi không.

Không dùng phê duyệt cũ để thực hiện lệnh sau khi điều kiện đã thay đổi đáng kể hoặc người duyệt đã hết thẩm quyền.

## 8. Ví dụ chuyển tiền doanh nghiệp cần hai approver

Giả sử doanh nghiệp gửi lệnh chuyển 2,4 tỷ đồng từ tài khoản thanh toán. Chính sách minh họa yêu cầu:

- Maker tạo lệnh.
- Checker độc lập kiểm tra người nhận, hóa đơn và số dư.
- Hai approver thuộc cấp thẩm quyền cùng phê duyệt.
- Releaser độc lập giải phóng lệnh.

Phân công:

| Người dùng | Vai trò | Kết quả |
|---|---|---|
| Lan | Maker | Tạo lệnh 2,4 tỷ |
| Minh | Checker | Kiểm tra hồ sơ, người nhận và số dư |
| Huy | Approver 1 | Chấp thuận |
| Huy | Approver 2 | Không hợp lệ vì trùng cá nhân với Approver 1 |
| Phương | Approver 2 | Chấp thuận độc lập |
| An | Releaser | Giải phóng sau khi xác nhận đủ hai phê duyệt |

Lệnh chỉ đủ điều kiện sau khi có Huy và Phương là hai người duyệt khác nhau. Nếu Huy cố xác nhận lần thứ hai bằng một user ID khác, hệ thống vẫn phải nhận diện cùng cá nhân và từ chối tính thành hai chữ ký.

Trong thời gian chờ duyệt, nếu ngân hàng giữ 2,4 tỷ đồng:

- Số dư sổ cái chưa giảm.
- Số dư khả dụng giảm 2,4 tỷ đồng cộng phí/hold khác nếu chính sách giữ cả phí.
- Hạn mức giao dịch trong ngày có thể bị giữ theo 2,4 tỷ.
- Khi đủ phê duyệt và thực hiện, khoản giữ được chuyển thành bút toán ghi Nợ; không trừ thêm lần nữa.

Nếu bị từ chối hoặc hết hạn trước khi gửi đi, khoản giữ được giải phóng. Nếu lệnh đã gửi đi và kết quả chưa rõ, phải tra soát thay vì giải phóng hoặc gửi lại.

## 9. Ví dụ thay đổi người thụ hưởng sau khi phê duyệt

Maker tạo lệnh trả 800 triệu đồng cho nhà cung cấp A. Checker xác minh hóa đơn và tài khoản A; approver chấp thuận. Sau đó maker thay tài khoản nhận sang tài khoản B.

Đây là thay đổi trọng yếu vì tiền sẽ đi tới người nhận khác. Hệ thống phải:

1. Hủy hiệu lực phê duyệt gắn với phiên bản người nhận A.
2. Giữ lịch sử quyết định cũ để kiểm toán.
3. Yêu cầu kiểm tra lại người nhận B và căn cứ thanh toán.
4. Yêu cầu phê duyệt lại theo ma trận.
5. Không giải phóng lệnh cho đến khi đủ phê duyệt mới.

Nếu người tạo dữ liệu người thụ hưởng B cũng là người duyệt thanh toán đầu tiên tới B, chính sách có thể yêu cầu một người độc lập kiểm tra dữ liệu người nhận mới. Điều này ngăn một cá nhân tự tạo người nhận rồi tự chuyển tiền đến người nhận đó.

## 10. Quyền theo vai trò và phạm vi dữ liệu

Quyền cần giới hạn theo sản phẩm, khách hàng, tài khoản, đơn vị, đồng tiền và ngưỡng giá trị. Có quyền “approver” chung không có nghĩa người dùng được duyệt mọi giao dịch.

| Phạm vi quyền | Ví dụ điều kiện |
|---|---|
| Sản phẩm | Chỉ được duyệt chuyển khoản, không được duyệt giải ngân hoặc L/C |
| Khách hàng | Chỉ xử lý danh sách khách hàng/đơn vị được phân công |
| Tài khoản | Chỉ duyệt giao dịch trên tài khoản thuộc phạm vi |
| Số tiền | Tối đa 500 triệu/giao dịch hoặc ngưỡng lũy kế |
| Đồng tiền | Chỉ được duyệt VND; giao dịch ngoại tệ cần cấp khác |
| Kênh | Chỉ duyệt lệnh quầy hoặc file thanh toán, không duyệt kênh khác |
| Đơn vị/địa bàn | Chỉ áp dụng cho chi nhánh hoặc đơn vị được giao |
| Rủi ro | Giao dịch người nhận mới/quốc gia rủi ro cao cần phê duyệt bổ sung |
| Thời hạn | Quyền có ngày bắt đầu/kết thúc và trạng thái hiệu lực |

Quyền phải được rà soát định kỳ và thu hồi khi nhân viên chuyển vị trí, nghỉ việc, thay đổi nhiệm vụ hoặc hết thời hạn ủy quyền. Không để quyền cũ tiếp tục hoạt động chỉ vì tài khoản người dùng chưa bị khóa.

## 11. Ủy quyền và người thay thế

Ủy quyền cần có phạm vi, người ủy quyền, người nhận ủy quyền, thời gian hiệu lực, ngưỡng giá trị, sản phẩm và điều kiện được phép. Người nhận ủy quyền không được nhận quyền vượt quá thẩm quyền của người ủy quyền hoặc vượt chính sách chung.

Các kiểm soát:

- Người ủy quyền không tự cấp quyền cho chính mình.
- Người nhận ủy quyền phải là cá nhân xác định và có đào tạo/quyền phù hợp.
- Không dùng ủy quyền để phá vỡ quy tắc maker không được approver cùng giao dịch.
- Không tính cùng một cá nhân hai lần trong quorum dù người đó có nhiều vai trò/ủy quyền.
- Ủy quyền hết hạn không được dùng để ký duyệt.
- Thu hồi ủy quyền phải có hiệu lực ngay theo quy tắc và được áp dụng cho giao dịch chưa hoàn tất.
- Khi người duyệt vắng mặt, chuyển giao theo quy trình; không chia sẻ mật khẩu, OTP hoặc token.

Nếu một approver đã ký trước khi ủy quyền hết hạn nhưng giao dịch chưa đủ quorum, cần xác định chữ ký đó còn hiệu lực hay phải ký lại theo chính sách. Quy tắc phải được công bố và lưu trong hồ sơ.

## 12. Giao dịch theo lô và phê duyệt file

File lương, thanh toán nhà cung cấp hoặc lệnh chuyển nhiều người nhận có thể được phê duyệt theo tổng lô, từng dòng hoặc kết hợp. Ngân hàng phải quy định:

- Tổng giá trị lô và tổng giá trị từng dòng.
- Có dòng nào vượt ngưỡng riêng không.
- Người thụ hưởng mới có yêu cầu phê duyệt bổ sung không.
- Một dòng bị từ chối có làm dừng cả lô hay chỉ dừng dòng đó.
- Người duyệt đã xem tổng lô hay toàn bộ chi tiết.
- Nội dung file có bị thay đổi sau khi ký duyệt không.
- Phí và tỷ giá được tính theo từng dòng hay toàn lô.

Nếu phê duyệt theo toàn bộ file, chữ ký phải gắn với phiên bản file cụ thể: số dòng, tổng tiền, đồng tiền, checksum/mã phiên bản theo quy trình ngân hàng. Thay đổi một dòng làm thay đổi người nhận hoặc số tiền phải khiến phê duyệt tương ứng hết hiệu lực.

Không chia một file lớn thành nhiều file nhỏ chỉ để né ngưỡng. Ngược lại, không gộp các file độc lập có chỉ thị và mục đích riêng nếu chính sách không yêu cầu tổng hợp.

## 13. Điều chỉnh số dư và giao dịch ngoại lệ

Các nghiệp vụ điều chỉnh thủ công có rủi ro cao vì có thể làm thay đổi số dư mà không có dòng tiền mới. Cần tách người đề nghị, người lập bút toán, người kiểm tra căn cứ và người phê duyệt.

Ví dụ:

- Điều chỉnh ghi Có nhầm cho khách hàng.
- Hoàn phí hoặc miễn lãi.
- Đảo bút toán chuyển tiền.
- Giải phóng khoản giữ chỗ.
- Điều chỉnh dư nợ khoản vay.
- Sửa ngày giá trị.
- Xóa hoặc đóng hồ sơ giao dịch chưa rõ kết quả.

Người tạo yêu cầu điều chỉnh không tự phê duyệt và không tự đóng hồ sơ đối soát. Bút toán phải có mã giao dịch gốc, lý do, số tiền, tài khoản Nợ/Có, ngày ghi sổ, ngày giá trị, tài liệu hỗ trợ và phê duyệt.

### 13.1. Bút toán minh họa khi chuyển tiền được thực hiện

Giả sử ngân hàng ghi Nợ tài khoản tiền gửi khách hàng 100 triệu đồng và chuyển sang tài khoản clearing:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng | 100.000.000 | |
| Tài khoản thanh toán/clearing chuyển tiền | | 100.000.000 |

Maker/checker/approver không tạo bút toán chỉ bằng việc hoàn tất vai trò. Bút toán được sinh khi giao dịch đạt điều kiện thực hiện và trạng thái ghi sổ theo quy trình.

### 13.2. Bút toán hoàn/đảo

Nếu giao dịch đã ghi Nợ nhưng sau đó được trả lại hợp lệ:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tài khoản clearing nhận hoàn | 100.000.000 | |
| Tiền gửi thanh toán khách hàng | | 100.000.000 |

Người duyệt hoàn/đảo phải độc lập với người đã tạo hoặc xử lý sai giao dịch theo chính sách. Không sửa trực tiếp số dư cuối cùng mà bỏ qua bút toán gốc và bút toán hoàn.

## 14. Giao dịch gửi lại và hai lệnh hợp lệ

Phân tách nhiệm vụ phải đi cùng kiểm soát chống ghi nhận trùng. Một lần retry do timeout không phải một giao dịch mới; hai chỉ thị riêng do khách hàng chủ động xác nhận là hai giao dịch độc lập.

| Trường hợp | Cách nhận diện | Yêu cầu phê duyệt và số dư |
|---|---|---|
| Retry cùng lệnh | Cùng mã lệnh gốc/khóa chống gửi trùng, cùng nội dung | Dùng trạng thái và phê duyệt của lệnh gốc; không giữ tiền, trừ tiền hoặc tính hạn mức lần hai |
| Hai lệnh độc lập | Hai mã lệnh và hai lần xác nhận hợp lệ | Mỗi lệnh đi qua kiểm soát/phê duyệt riêng theo chính sách; có thể cùng trừ tiền nếu cả hai thực hiện |
| Cùng số tiền, cùng người nhận, khác mã | Có thể là hai giao dịch hợp lệ | Không tự gộp; kiểm tra ý định khách hàng và mã lệnh |
| Cùng mã nhưng thay đổi nội dung | Nội dung không khớp phiên bản đã duyệt | Từ chối xung đột; yêu cầu tạo phiên bản/yêu cầu mới và phê duyệt lại |
| Timeout sau khi đã gửi sang clearing | Kết quả chưa rõ | Giữ trạng thái tra soát; không tự gửi lại lệnh hoặc giải phóng tiền khi chưa xác minh |

Ví dụ tài khoản doanh nghiệp có số dư khả dụng 300 triệu đồng. Maker tạo lệnh P-100 chuyển 100 triệu, đã được duyệt và ghi Nợ nhưng kênh không nhận phản hồi. Lệnh P-100 được gửi lại cùng mã. Hệ thống phải tra cứu lệnh gốc, chỉ giữ một giao dịch 100 triệu và không yêu cầu phê duyệt/ghi Nợ lần hai.

Sau đó doanh nghiệp chủ động tạo P-101 chuyển thêm 100 triệu cho cùng người nhận. Đây là chỉ thị mới. Nếu số dư và hạn mức còn đủ, P-101 phải được phê duyệt và thực hiện như giao dịch độc lập. Nếu cả P-100 và P-101 hoàn tất, tổng tiền trừ là 200 triệu đồng.

Không dùng số tiền và người nhận làm khóa chống trùng duy nhất. Không dùng một phê duyệt của P-100 để áp dụng cho P-101 dù hai lệnh có nội dung giống nhau.

## 15. Kết quả chưa rõ và quy trình tra soát

Sau khi releaser gửi lệnh, kênh có thể timeout hoặc đối tác chưa phản hồi. Trạng thái cần phân biệt:

- Đã phê duyệt nhưng chưa giải phóng.
- Đã giải phóng và gửi đi.
- Đã ghi Nợ nguồn, đang chờ clearing.
- Ngân hàng nhận đã ghi Có.
- Bị từ chối nhưng tiền chưa được hoàn.
- Đang hoàn tiền.
- Đã hoàn tiền/đã đảo.
- Chưa xác nhận ngân hàng đã tiếp nhận.

Trong thời gian chưa rõ kết quả:

- Không cho maker tạo một lệnh thay thế dưới mã mới chỉ vì không thấy phản hồi, trừ khi đã xác minh lệnh gốc chưa được tiếp nhận hoặc có chỉ thị mới rõ ràng.
- Không cho approver phê duyệt lại cùng một lệnh như thể đó là giao dịch mới.
- Không giải phóng khoản giữ hoặc hạn mức khi giao dịch có thể đã được thực hiện.
- Không ghi Nợ lần hai nếu sổ đã có bút toán.
- Gắn người phụ trách tra soát và thời hạn xử lý.
- Đối chiếu mã lệnh, mã đối tác, tài khoản clearing, bút toán và xác nhận ngân hàng nhận.

Nếu khách hàng thực sự muốn tạo giao dịch mới trong lúc giao dịch cũ chưa rõ, phải cảnh báo về nguy cơ thanh toán trùng, ghi nhận xác nhận mới và áp dụng quy trình rủi ro/ủy quyền phù hợp. Hai lệnh vẫn phải có mã và lịch sử riêng.

## 16. Quy trình khẩn cấp và quyền ghi đè

Một số tình huống như sự cố thanh toán diện rộng hoặc giao dịch cần xử lý ngoài giờ có thể yêu cầu quyền khẩn cấp. Quyền khẩn cấp không được xóa bỏ nguyên tắc phân tách nhiệm vụ.

Quy tắc tham chiếu:

- Chỉ cấp quyền trong phạm vi và thời gian tối thiểu cần thiết.
- Có người phê duyệt độc lập trước khi cấp quyền nếu điều kiện cho phép.
- Nếu quy trình khẩn cấp cho phép hành động trước, phải có phê duyệt hậu kiểm trong thời hạn quy định.
- Ghi rõ lý do, người yêu cầu, người cấp, người sử dụng, giao dịch và dữ liệu bị tác động.
- Không dùng quyền khẩn cấp để tự duyệt giao dịch của chính mình mà không có kiểm soát bù trừ được phê duyệt.
- Thu hồi quyền ngay khi hết sự cố hoặc hết thời hạn.
- Đưa giao dịch vào danh sách hậu kiểm và đối soát riêng.

Một thao tác khẩn cấp không được dùng làm lý do bỏ qua lưu vết hoặc tự xác nhận giao dịch thành công khi chưa có bằng chứng.

## 17. Tách nhiệm vụ trong giải ngân và giao dịch tín dụng

Phê duyệt tín dụng, phê duyệt giải ngân và thực hiện chuyển tiền là các quyết định khác nhau:

| Vai trò/điểm kiểm soát | Nội dung |
|---|---|
| Cán bộ quan hệ/khởi tạo hồ sơ | Tập hợp hồ sơ, nhập yêu cầu giải ngân và thông tin người nhận |
| Bộ phận tín dụng/kiểm soát điều kiện | Kiểm tra điều kiện tiên quyết, chứng từ, mục đích, tài sản bảo đảm và lịch giải ngân |
| Người phê duyệt tín dụng/giải ngân | Chấp thuận khoản vay hoặc từng lần rút trong thẩm quyền |
| Bộ phận vận hành tín dụng | Xác minh điều kiện đã hoàn tất và số tiền giải ngân |
| Người giải phóng thanh toán | Thực hiện chuyển tiền theo chỉ thị đã duyệt |
| Bộ phận đối soát | Đối chiếu dư nợ, tài khoản nhận, bút toán và chứng từ giải ngân |

Phê duyệt hạn mức tín dụng không đồng nghĩa đã giải ngân. Khi phê duyệt một lần rút, ngân hàng có thể giữ phần hạn mức tương ứng theo chính sách; dư nợ gốc chỉ tăng khi tiền thực sự được giải ngân và ghi nhận theo ngày giá trị.

Nếu người lập hồ sơ tín dụng cũng là người tạo lệnh giải ngân, cần người khác kiểm tra điều kiện và người có thẩm quyền phê duyệt. Người giải phóng tiền không được tự thay đổi người nhận hoặc số tiền sau khi duyệt.

## 18. Phê duyệt giao dịch thương mại và ngoại tệ

Các giao dịch như mở L/C, sửa đổi L/C, phát hành bảo lãnh, thanh toán quốc tế và chiết khấu chứng từ có thể tạo cam kết ngoại bảng trước khi phát sinh dòng tiền. Phê duyệt phải xét tổng exposure, không chỉ số tiền sẽ chuyển ngay.

Ví dụ khi phát hành L/C:

- Người lập tạo yêu cầu và bộ chứng từ/hợp đồng.
- Checker kiểm tra người thụ hưởng, ngân hàng, quốc gia, điều kiện chứng từ, ký quỹ và hạn mức.
- Approver duyệt giá trị cam kết và kỳ hạn.
- Releaser phát hành sau khi đủ điều kiện.
- Bộ phận vận hành theo dõi xuất trình, thanh toán và giải phóng cam kết.

Người lập sửa đổi tăng giá trị L/C không được tự duyệt phần hạn mức tăng. Người xử lý sai biệt chứng từ không tự miễn sai biệt nếu chính sách yêu cầu phê duyệt độc lập. Khi thanh toán, cam kết ngoại bảng phải giảm đúng phần đã được thực hiện và khoản tài trợ/dư nợ được ghi nhận riêng.

Với giao dịch ngoại tệ, ngưỡng phê duyệt phải quy định tỷ giá tham chiếu, thời điểm quy đổi, phí và exposure. Nếu tỷ giá thay đổi làm giá trị quy đổi vượt ngưỡng sau khi phê duyệt, phải áp dụng quy tắc tái phê duyệt đã công bố.

## 19. Quyền phê duyệt khi nhân viên đổi vị trí hoặc nghỉ việc

Phân tách nhiệm vụ chỉ có hiệu lực nếu quyền truy cập được cập nhật kịp thời:

- Khi nhân viên chuyển phòng ban, thu hồi vai trò không còn phù hợp trước khi cấp vai trò mới có xung đột.
- Khi nghỉ việc hoặc đình chỉ quyền, vô hiệu hóa đăng nhập và chữ ký còn hiệu lực.
- Khi hết ủy quyền, không cho phép ký duyệt giao dịch mới.
- Giao dịch đang chờ phải được chuyển cho người đủ thẩm quyền; không tự động kế thừa chữ ký của người đã mất quyền nếu chính sách không cho phép.
- Danh sách approver và hạn mức cần được rà soát định kỳ bởi đơn vị có trách nhiệm.
- Quyền quản trị kỹ thuật không tự động trao quyền phê duyệt nghiệp vụ.

## 20. Lưu vết phê duyệt và bằng chứng kiểm toán

Mỗi bước phải lưu tối thiểu:

- Mã giao dịch và mã phiên bản nội dung được duyệt.
- Vai trò và cá nhân thực hiện.
- Đơn vị/phạm vi quyền và hạn mức có hiệu lực tại thời điểm đó.
- Thời điểm tạo, gửi, xem, phê duyệt, từ chối, giải phóng và thực hiện.
- Kết quả kiểm tra số dư/hạn mức và ngoại lệ.
- Nội dung người duyệt đã xác nhận.
- Lý do từ chối hoặc yêu cầu bổ sung.
- Thông tin ủy quyền/delegation nếu có.
- Lịch sử sửa đổi trước/sau và các phê duyệt bị vô hiệu.
- Bút toán và trạng thái clearing/thanh toán cuối cùng.

Không chỉ lưu “đã được duyệt” mà thiếu danh tính người duyệt và phiên bản giao dịch. Không cho phép xóa lịch sử chữ ký hoặc thay người duyệt trong log để làm giao dịch trông như đã được phê duyệt từ đầu.

## 21. Tải cao, đồng thời phê duyệt và tính đúng số dư

Vào ngày trả lương, ngày đáo hạn hoặc giờ cao điểm, nhiều lệnh có thể cùng chờ một người duyệt hoặc cùng sử dụng một hạn mức. Quy tắc nghiệp vụ phải bảo đảm:

- Mỗi giao dịch được đếm một lần trong hạn mức và số dư giữ chỗ.
- Hai approver độc lập được xác định theo danh tính cá nhân, không chỉ theo user ID.
- Khi hai approver xử lý đồng thời, hệ thống chỉ ghi nhận đủ quorum một lần.
- Một approver đã bị thu hồi quyền hoặc hết ủy quyền không được ký sau thời điểm hết hiệu lực.
- Khi lệnh thay đổi nội dung, các phê duyệt cũ không được áp dụng cho phiên bản mới.
- Khi nhiều giao dịch cùng kiểm tra số dư, không giao dịch nào được dựa trên cùng một số dư cũ để cùng sử dụng vượt số dư khả dụng.
- Khi nhiều giao dịch cùng dùng hạn mức, phải giữ/chiếm dụng theo trạng thái mới nhất và chính sách tổng hợp.
- Retry cùng mã không tạo thêm lần giữ tiền, lần phê duyệt, lần ghi Nợ hoặc lần sử dụng hạn mức.
- Hai lệnh độc lập được xử lý riêng và có thể cùng làm giảm số dư nếu đều hợp lệ.

Đo p95/p99 cho thời gian từ gửi duyệt đến khi cập nhật trạng thái, từ đủ quorum đến giải phóng, và từ gửi đi đến khi có kết quả đối tác. SLA phải đặt theo sản phẩm/kênh và không được đánh đổi tính đúng của số dư hoặc tính độc lập của người duyệt.

## 22. Đối soát cuối ngày và báo cáo vi phạm phân tách nhiệm vụ

Đối soát cần nối được lệnh, người thực hiện, quyết định, số dư và bút toán:

1. Danh sách lệnh được tạo trong ngày và người maker.
2. Danh sách checker và kết quả kiểm tra.
3. Danh sách approver/co-approver, quorum và thẩm quyền tại thời điểm ký.
4. Danh sách releaser và thời điểm gửi đi.
5. Các trường dữ liệu thay đổi sau phê duyệt và quyết định bị vô hiệu.
6. Lệnh bị từ chối, hủy, hết hạn hoặc đang tra soát.
7. Số tiền đang giữ, hạn mức đang giữ và phần đã sử dụng.
8. Bút toán ghi Nợ/ghi Có, clearing, reversal và hoàn tiền.
9. Các giao dịch retry và các giao dịch độc lập cùng tài khoản.
10. Các trường hợp một cá nhân xuất hiện ở hai vai trò xung đột.
11. Quyền ủy quyền, quyền khẩn cấp và các lần ghi đè.
12. Ngoại lệ, người xử lý, người duyệt hậu kiểm và thời hạn khắc phục.

Vi phạm cần được phân loại: tự phê duyệt, thiếu quorum, chữ ký từ người hết quyền, sửa nội dung sau duyệt, người tạo người nhận tự duyệt giao dịch đầu tiên, người lập điều chỉnh tự duyệt, hoặc giao dịch thực hiện trước khi đủ phê duyệt.

Không chỉ báo cáo số lượng vi phạm; cần chỉ ra giao dịch, số tiền, tác động số dư/hạn mức, người liên quan, bút toán và biện pháp khắc phục.

## 23. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| AP-01 | Maker tạo lệnh và tự chuyển sang checker | Bị từ chối do cùng cá nhân thực hiện hai vai trò xung đột. |
| AP-02 | Maker tự phê duyệt lệnh của mình | Không ghi nhận phê duyệt; giao dịch không được thực hiện. |
| AP-03 | Maker dùng user ID thứ hai để tự phê duyệt | Hệ thống nhận diện cùng cá nhân và từ chối tính là người duyệt độc lập. |
| AP-04 | Hai approver được yêu cầu nhưng cùng một cá nhân ký bằng hai vai trò | Không đủ quorum; giao dịch tiếp tục chờ người duyệt độc lập. |
| AP-05 | Hai approver là hai cá nhân khác nhau và đều có quyền | Ghi nhận đủ quorum theo ma trận và đúng phiên bản giao dịch. |
| AP-06 | Approver không có hạn mức đủ cao | Từ chối hoặc chuyển cấp; không ghi nhận phê duyệt vượt quyền. |
| AP-07 | Người duyệt đã hết thời hạn ủy quyền | Chữ ký không được chấp nhận sau thời điểm hết hiệu lực. |
| AP-08 | Người nhận ủy quyền có ngưỡng thấp hơn giá trị giao dịch | Không cho phê duyệt; chuyển cấp có thẩm quyền. |
| AP-09 | Checker đồng thời là approver trong giao dịch rủi ro cao | Bị chặn nếu ma trận yêu cầu hai cá nhân riêng biệt. |
| AP-10 | Approver đồng thời là releaser trong giao dịch yêu cầu giải phóng độc lập | Không cho giải phóng; yêu cầu releaser khác. |
| AP-11 | Người tạo người thụ hưởng mới tự duyệt thanh toán đầu tiên khi chính sách yêu cầu độc lập | Bị chặn và yêu cầu kiểm tra/phê duyệt độc lập. |
| AP-12 | Người thay đổi hạn mức tự phê duyệt giao dịch sử dụng phần hạn mức vừa tăng | Bị chặn theo quy tắc xung đột; yêu cầu người duyệt khác. |
| AP-13 | Giao dịch vượt ngưỡng giá trị | Chuyển đến đủ cấp/phối hợp approver theo ma trận; không chia nhỏ để né ngưỡng. |
| AP-14 | Nhiều lệnh liên quan cùng hợp đồng được tách nhỏ | Áp dụng quy tắc tổng hợp đã định nghĩa; không bỏ qua cấp duyệt tổng giá trị. |
| AP-15 | Hai giao dịch độc lập cùng số tiền/người nhận | Không tự gộp; từng lệnh được phê duyệt và ghi nhận riêng. |
| AP-16 | Maker sửa tài khoản nhận sau khi lệnh đã duyệt | Phê duyệt cũ mất hiệu lực; lệnh quay lại kiểm tra và duyệt. |
| AP-17 | Maker sửa số tiền/đồng tiền/ngày giá trị sau duyệt | Yêu cầu đánh giá lại hạn mức và phê duyệt theo phiên bản mới. |
| AP-18 | Maker chỉ sửa trường mô tả được chính sách xác định không trọng yếu | Ghi audit log; giữ phê duyệt nếu và chỉ nếu quy tắc cho phép. |
| AP-19 | Lệnh đang chờ checker/approver và có giữ tiền | Số dư sổ cái không giảm; số dư khả dụng giảm đúng khoản giữ. |
| AP-20 | Lệnh bị từ chối trước khi gửi đi | Không ghi Nợ; giải phóng khoản giữ và hạn mức khi xác nhận lệnh không còn hiệu lực. |
| AP-21 | Lệnh hết hạn khi chưa thực hiện | Không cho thực hiện bằng phê duyệt cũ; xử lý giữ tiền/hạn mức theo quy tắc hết hạn. |
| AP-22 | Lệnh đã duyệt nhưng chưa được releaser giải phóng | Chưa ghi Nợ/chuyển tiền; duy trì hoặc giải phóng reservation theo chính sách và thời hạn. |
| AP-23 | Lệnh được giải phóng và thực hiện thành công | Ghi Nợ/ghi Có đúng một lần; chuyển reservation thành sử dụng thực tế, không trừ trùng. |
| AP-24 | Lệnh đã gửi đi nhưng timeout, chưa rõ kết quả | Giữ trạng thái tra soát; không gửi lại, ghi Nợ hoặc phê duyệt lần hai theo suy đoán. |
| AP-25 | Cùng mã lệnh được retry nhiều lần | Chỉ một giao dịch, một chuỗi phê duyệt và tối đa một lần trừ tiền/giữ hạn mức. |
| AP-26 | Khách hàng tạo lệnh mới với mã riêng sau lệnh trước | Xử lý như giao dịch độc lập nếu có xác nhận mới; áp dụng kiểm tra số dư/hạn mức và phê duyệt riêng. |
| AP-27 | Hai giao dịch cùng kiểm tra một số dư và được gửi đồng thời | Không cho cả hai cùng sử dụng vượt số dư khả dụng; giữ/kiểm tra theo trạng thái mới nhất. |
| AP-28 | Hai giao dịch cùng dùng một hạn mức tín dụng | Reservation/exposure được cập nhật đúng; không vượt hạn mức khi xử lý đồng thời. |
| AP-29 | Lệnh thanh toán theo lô có một dòng bị sửa sau phê duyệt | Phê duyệt của phiên bản lô bị vô hiệu theo phạm vi ảnh hưởng; không thực hiện dòng đã đổi bằng chữ ký cũ. |
| AP-30 | Người lập bút toán điều chỉnh tự phê duyệt | Bị chặn; yêu cầu người duyệt độc lập và có căn cứ/bằng chứng. |
| AP-31 | Quyền khẩn cấp được cấp | Có phạm vi, thời hạn, người cấp, người sử dụng, nhật ký và hậu kiểm theo chính sách. |
| AP-32 | Nhân viên chuyển vị trí/nghỉ việc | Quyền cũ bị thu hồi; giao dịch chờ được chuyển cho người đủ thẩm quyền, không dùng chữ ký mới từ người đã mất quyền. |
| AP-33 | Hết ngày còn lệnh đang tra soát | Có mã tham chiếu, người phụ trách, trạng thái tiền/ghi sổ, số dư/hạn mức đang giữ và hạn xử lý. |
| AP-34 | Đối soát phát hiện cùng cá nhân ở hai vai trò xung đột | Ghi nhận vi phạm, chỉ rõ giao dịch/số tiền/tác động và chuyển xử lý theo thẩm quyền. |

Không cho cùng một người thực hiện các vai trò bị xung đột đạt yêu cầu khi mỗi giao dịch có ma trận vai trò và thẩm quyền rõ ràng; cùng một cá nhân không thể tự tạo, tự kiểm tra, tự phê duyệt hoặc tự giải phóng lệnh trái chính sách; chữ ký gắn với đúng phiên bản giao dịch và còn hiệu lực; số dư/hạn mức chỉ thay đổi theo trạng thái thực tế; retry không tạo lần giữ/ghi Nợ/phê duyệt thứ hai; và hai lệnh độc lập vẫn được xử lý riêng, có thể đối soát đến từng người và bút toán.
