# Điều kiện chuyển trạng thái dựa trên hàng thực tế và chứng từ

> Trạng thái logistics là một kết luận về đúng phần hàng hoặc phần việc đã có đủ căn cứ, không phải bản sao của dòng quét mới nhất. Mỗi lần chuyển trạng thái phải trả lời được kiện nào, sự việc gì đã xảy ra, bằng chứng nào đủ cho kết luận đó và phần nào vẫn cần người xử lý.

## Mục tiêu học tập

- Phân biệt kết quả của đơn hàng, kiện hàng, vận đơn, lần giao và khoản thu để không chuyển trạng thái vượt phạm vi bằng chứng.
- Thiết kế điều kiện chuyển có đủ sự việc thực tế, chứng từ, thẩm quyền, thời điểm và chính sách áp dụng.
- Quyết định chấp nhận, chờ xác minh hoặc không chấp nhận hiệu lực cho bản quét trùng, dữ liệu muộn và hồ sơ xung đột.
- Lập bảng kết quả giao nhận và đối chiếu COD mà không dùng chênh lệch tiền để sửa sự thật về hàng.
- Viết tiêu chí nghiệm thu cho bàn giao một phần, POD thiếu phạm vi và sửa sai có dấu vết.

Tại cửa kho, xe đã đến nhưng chưa dỡ hàng. Tại điểm phát, nhân viên có ảnh một kiện nhưng không có xác nhận người nhận. Cuối ca, vận đơn hiển thị giao thành công nhưng bảng kê tiền chưa khớp. Cả ba tình huống đều có dữ liệu mới, song không đủ để kết luận “đã nhận đủ”, “đã giao đúng” hoặc “đã hoàn tất” theo cùng một cách.

Bài học xây dựng điều kiện chuyển trạng thái cho mạng giao nhận nội địa giả định. Các tên trạng thái, mã, giờ và chính sách dưới đây là cấu hình học tập, không phải quy trình bắt buộc của mọi doanh nghiệp hay kết luận về trách nhiệm bồi thường. Trọng tâm là xác nhận kết quả vận hành từ hàng thực tế, nhật ký quét, chứng từ bàn giao, bằng chứng giao hàng và bảng kê COD.

## 1. Gắn trạng thái với đúng đối tượng và đúng nghĩa vụ

Một bước chuyển chỉ có nghĩa khi xác định được **đối tượng đang thay đổi**. Không nên bắt đầu bằng danh sách “mới tạo → đang đi → thành công” rồi dùng chung cho mọi cấp.

| Đối tượng | Điều trạng thái cần mô tả | Ví dụ kết luận đúng phạm vi | Không được suy ra từ đó |
|---|---|---|---|
| Đơn hàng | Kết quả thực hiện yêu cầu thương mại theo phần hàng và chính sách đã chốt | Một phần hàng đã giao, một phần đang hoàn | Mọi kiện đã giao; mọi khoản tiền đã đối soát |
| Kiện hàng | Nhận giữ, vị trí được xác nhận, kết quả giao hoặc hoàn của một đơn vị vật lý | K-A đã được điểm phát chấp nhận nhận giữ | K-B cùng vận đơn cũng đã đến điểm phát |
| Vận đơn | Kết quả dịch vụ cho phạm vi các kiện được liên kết | Hai kiện giao, một kiện nhận hoàn | Cả đơn thương mại đã xử lý xong hoặc người gửi đã nhận tiền |
| Lần giao | Kết quả của một lượt thực hiện có phạm vi và người thực hiện cụ thể | LG-B-01 không giao được vì người nhận từ chối | Kiện B đã về đến nơi nhận hoàn |
| Khoản thu COD | Tiền thực thu, người đang quản lý và bước đối chiếu/nộp/chuyển tiền | Khoản TH-A-01 đã thu 300.000 đồng | Quỹ đã nhận đủ 300.000 đồng; chủ hàng đã được chuyển tiền |

Một kiện còn có nhiều chiều thông tin song song. Ví dụ, K-A có kết quả giao là **đã giao**, bằng chứng giao là **đã xác minh**, khoản COD là **đã thu, chưa đối chiếu nộp**. Không ép ba kết quả thành một nhãn “hoàn tất” nếu bộ phận vận hành vẫn cần hành động.

Các câu hỏi cần chốt cho mỗi chiều trạng thái:

- Trạng thái nói về **hàng**, **công việc**, **chứng từ** hay **tiền**?
- Nó mô tả một kết quả đã xảy ra, một lệnh được duyệt hay một kế hoạch sắp làm?
- Bên nào có quyền xác nhận và xác nhận cho phạm vi nào?
- Bằng chứng cho phép kết luận đến đâu: nhận một kiện còn nguyên bao, hay đã kiểm đủ sản phẩm bên trong?
- Nếu thiếu dữ liệu, sẽ biểu diễn “chưa xác minh” và giao ai xử lý thay vì khẳng định một sự việc chưa biết?

“Không đủ căn cứ chuyển” không đồng nghĩa “sự việc chắc chắn chưa xảy ra”. Hàng có thể đã được bàn giao ngoài thực tế nhưng chứng từ chưa về. Khi đó cần giữ phân biệt giữa **bên giữ cuối cùng đã xác nhận** và **bên được báo đang giữ, chờ kiểm chứng**. Không dùng sự thiếu chứng từ để phủ nhận tình trạng thực địa hoặc tự kết luận ai gây mất hàng.

## 2. Mô tả một bước chuyển bằng điều kiện đạt, không chỉ bằng nút bấm

Mỗi bước chuyển nên có một hồ sơ quy tắc đủ cho người kho, điều phối và đối soát cùng hiểu:

| Thành phần | Nội dung cần nêu | Ví dụ: xác nhận nhận tại điểm phát |
|---|---|---|
| Phạm vi | Kiện, chặng, đợt hoặc dòng hàng nào | K-A, thuộc chặng CX-52, điểm BC-D |
| Trước chuyển | Những trạng thái hoặc căn cứ lịch sử được chấp nhận | Có phạm vi bàn giao hợp lệ; chưa có xác nhận nhận trùng |
| Sự việc thực tế | Việc gì phải được thực hiện | Kiện được xuất trình, kiểm mã và chấp nhận tại BC-D |
| Chứng cứ tối thiểu | Chứng từ nào xác nhận điều gì | Dòng nhận K-A trên biên bản BG-02; người nhận, giờ, tình trạng |
| Điều kiện dịch vụ | Ràng buộc bổ sung đã thống nhất | Nhận từng kiện; thiếu kiện không chặn xác nhận kiện thực nhận |
| Thẩm quyền | Người/vai trò nào được xác nhận | Nhân viên nhận ca được phân quyền cho BC-D |
| Kết quả | Những trường hợp được công nhận | Nhận giữ K-A tại BC-D; không tự thêm kết quả giao khách |
| Không đạt | Phần việc còn mở và người xử lý | K-C chưa có căn cứ nhận: mở sai lệch, điều phối chặng xác minh |
| Dấu vết | Nguồn, phiên bản, lý do quyết định | Lưu tham chiếu BG-02, bản tin nguồn, quy tắc đang áp dụng |

Có thể diễn đạt quy tắc bằng câu:

**Cho phép xác nhận kết quả T đối với phạm vi P khi sự việc thuộc T đã được thực hiện, bằng chứng hợp lệ bao phủ P, người xác nhận có quyền và không còn xung đột chặn T theo chính sách có hiệu lực.**

Đây là mẫu suy luận nghiệp vụ, không phải phép khẳng định rằng chỉ cần một chuỗi điều kiện máy móc là mọi sự thật được chứng minh. Các trường hợp tranh chấp, bằng chứng không rõ hoặc tình trạng hàng cần kiểm trực tiếp phải có đường xử lý của người có thẩm quyền.

### Phân biệt ba kết quả khi tiếp nhận yêu cầu chuyển

1. **Chấp nhận:** đủ căn cứ; cập nhật kết quả trong đúng phạm vi và lưu lý do.
2. **Chờ xác minh:** sự việc có thể đã xảy ra nhưng thiếu liên kết, thiếu chứng từ hoặc có mâu thuẫn. Không gán thành công, cũng không tự ghi là thất bại của lần thực hiện.
3. **Không chấp nhận hiệu lực yêu cầu:** bản gửi trùng, người không có quyền hoặc kết quả không phù hợp quy tắc. Vẫn giữ dấu vết phù hợp để giải thích yêu cầu đã được xử lý thế nào.

Ví dụ, “không có ảnh” không tự động là giao thất bại. Dịch vụ có thể yêu cầu loại POD khác. Ngược lại, có ảnh không tự động đủ nếu chính sách yêu cầu xác nhận người nhận và ảnh không chỉ ra kiện nào được nhận. Phải kiểm theo bộ bằng chứng đã thống nhất, không tự thay điều kiện sau khi đã vận hành.

## 3. Bảy cổng kiểm tra trước khi xác nhận chuyển trạng thái

### 3.1. Cổng định danh và phạm vi

Xác minh mã đang chỉ đến đúng kiện, vận đơn, lần giao hoặc khoản thu. Mã vận đơn có ba kiện không thể được dùng thay cho mã từng kiện trong công đoạn chỉ kiểm nhận từng kiện. Mã khách hàng tham chiếu có thể không duy nhất giữa nhiều khách hoặc giữa nhiều đợt.

Khi kiện đổi nhãn, phải nối sự kiện theo danh tính và hiệu lực ánh xạ đã xác nhận. Không tạo một kiện mới chỉ vì đối tác phát sinh mã nhãn mới; cũng không ghép hai kiện chỉ vì chuỗi mã trông giống nhau. Nếu chưa phân giải được, giữ hồ sơ chờ, không áp kết quả vào đối tượng được đoán.

### 3.2. Cổng sự việc và mức kiểm thực tế

Xác định công đoạn đã kiểm gì:

- Xe đến cổng chứng minh một mốc phương tiện, chưa chứng minh mọi kiện đã được dỡ và nhận.
- Quét đọc mã chứng minh có bản ghi đọc; còn phải kiểm mã, nơi đọc, công đoạn và thẩm quyền.
- Quét túi/lồng niêm phong có thể đủ xác nhận nhận vật chứa theo thỏa thuận, nhưng không mặc nhiên chứng minh đã kiểm độc lập từng kiện con.
- Biên bản nhận ba kiện còn nguyên bao không tự chứng minh đủ ba mươi món bên trong.
- Nhân viên bấm “đã xuất” trước khi hàng rời điểm là thao tác dự kiến sai thời điểm, không phải bằng chứng hoàn thành xuất thực tế.

Nếu chính sách cho phép suy nhận giữ của kiện con từ vật chứa, cần ghi rõ danh sách thành phần có hiệu lực, mức kiểm và cách xử lý niêm phong bất thường. Không trộn “nhận giữ theo bao” với “đã mở đếm từng kiện” trong cùng một báo cáo mà không có chỉ báo phân biệt.

### 3.3. Cổng chứng từ và tính liên quan

Một bằng chứng dùng cho bước chuyển cần nối được với đối tượng, công đoạn và người xác nhận. Tối thiểu phải biết nó xác nhận **đã làm gì**, **cho hàng nào**, **lúc nào**, **ở đâu** và **do ai cung cấp/chấp nhận** theo quy trình.

| Chứng từ hoặc dữ liệu | Có thể hỗ trợ xác nhận | Không tự hỗ trợ xác nhận |
|---|---|---|
| Danh sách dự kiến bàn giao | Phạm vi phải đối chiếu | Tất cả hàng đã giao và được nhận |
| Biên bản có kết quả từng kiện | Số kiện bên nhận chấp nhận, thiếu/thừa/hỏng được ghi nhận | Chất lượng bên trong ngoài mức kiểm đã thực hiện |
| Nhật ký quét có công đoạn và thiết bị | Một sự kiện quan sát hoặc thao tác có bối cảnh | Quyền sở hữu; kết luận bồi thường; tiền đã chuyển |
| POD gắn kiện/lần giao/người nhận | Kết quả giao trong phạm vi được xác nhận | Mọi kiện của vận đơn đã giao hoặc COD đã nộp đủ |
| Bảng kê và xác nhận quỹ thực nhận | Khoản tiền đã được bàn giao tại bước nộp | Hàng đã giao đúng; chủ hàng đã nhận chuyển khoản |
| Quyết định chuyển hoàn | Cho phép khởi động luồng hoàn theo phạm vi | Kiện đã được nhận lại tại đích hoàn |

POD là bằng chứng giao hàng, không chỉ là một trường ảnh. Hình thức có thể là ký nhận, xác nhận điện tử hoặc bộ bằng chứng khác được dịch vụ chấp nhận. Không thu thập giấy tờ cá nhân vượt nhu cầu xác minh; phân quyền xem chứng từ và giữ phần cần thiết cho truy vết theo chính sách đã được phê duyệt.

### 3.4. Cổng quyền xác nhận và điều kiện dịch vụ

Người có quyền giao việc chưa chắc có quyền xác nhận đã thực hiện. Người đang cầm hàng chưa chắc được đổi người nhận, giảm COD hoặc quyết định hoàn. Quyền cần gắn với cơ sở, nhiệm vụ, phạm vi kiện và thời điểm hiệu lực.

Giao một phần chỉ được chấp nhận khi dịch vụ cho phép và phạm vi phần giao có thể xác định. Không tự mở kiện, chia COD theo số kiện hoặc bỏ điều kiện người nhận vì cần đóng chuyến. Nếu điều kiện mới chưa được chấp thuận, ghi yêu cầu thay đổi và người cần quyết định; đừng sửa trạng thái cho phù hợp với hành động mong muốn.

### 3.5. Cổng thời điểm và chuỗi diễn biến

Lưu riêng giờ sự việc và giờ hệ thống tiếp nhận. Đồng bộ muộn không làm sự việc trở thành một lần thực hiện mới. Tuy nhiên, cũng không chỉ sắp xếp theo giờ do thiết bị khai rồi tin hoàn toàn: đồng hồ có thể sai, nhầm ngày hoặc nằm ngoài ca/nhiệm vụ.

Một POD xảy ra lúc 13:00, tải lên 15:00 có thể là căn cứ giao lúc 13:00 sau khi kiểm chứng. Bản quét “ra phát” xảy ra 12:30 nhưng tới lúc 15:05 không được kéo kiện từ đã giao trở lại ra phát. Nó có thể bổ sung mốc còn thiếu trong lịch sử.

Nếu POD xuất hiện trước khi có bản tin ra phát, không bịa một bản quét ra phát. Quy trình có thể cho phép xác minh POD và dữ kiện phân công để chấp nhận kết quả cuối, đồng thời mở ngoại lệ thiếu dấu vết. Những quy trình bắt buộc đủ chứng từ tiên quyết thì giữ chờ. Chính sách phải nêu lựa chọn này từ trước.

### 3.6. Cổng không trùng và không xung đột

Cùng định danh sự kiện, cùng nguồn và cùng nội dung được gửi lại phải cho cùng kết quả xử lý, không phát sinh một lần nhận, một lần giao hay một khoản thu nữa. Không chỉ so nội dung hiển thị để nhận diện trùng: hai lần giao thật có thể cùng người, cùng kiện và cùng loại lý do.

Hai bản có cùng định danh nhưng khác số tiền hoặc kết quả là **xung đột dữ liệu**, không phải một bản cập nhật vô hại. Tách chúng để xác minh phiên bản/sửa sai; không lấy bản đến sau làm chuẩn mặc định.

Nếu đã có POD được công nhận nhưng một bản khác báo khách từ chối trong cùng lần giao, cần khoanh đúng kết quả đang tranh chấp. Không xóa cả lịch sử, không tự hoàn tiền hay tự mở luồng hoàn khi chưa biết thực địa và quyết định có thẩm quyền.

### 3.7. Cổng tác động đến đối tượng liên quan

Trước khi chốt, xác định các kết quả **được** và **không được** kéo theo:

- Nhận K-A không kéo K-B thành đã nhận.
- Giao K-A có thể đổi tổng hợp vận đơn thành giao một phần, không nhất thiết đổi toàn vận đơn thành thành công.
- Kiện bị từ chối nhận kết thúc một lần giao nhưng không tự hoàn tất luồng hoàn.
- Thu đúng 300.000 đồng gắn với một POD không tự chốt bước nộp tiền.
- Đối chiếu nộp tiền đủ không thay thế mốc chuyển tiền cho người gửi.

Tổng hợp cần đọc toàn bộ phạm vi có hiệu lực và chính sách kết thúc, không chỉ đọc bản ghi vừa thay đổi. Khi một kiện được tách hoặc thay thế hợp lệ, cần dùng cấu trúc hàng có hiệu lực; không đếm cả kiện gốc đã đóng và các kiện đầu ra như hai nghĩa vụ phải giao riêng.

## 4. Bảng quyết định chuyển trạng thái ở các điểm chính

Bảng dưới dùng tên nghiệp vụ của mạng giả định. Một doanh nghiệp có thể tách hoặc gộp trạng thái khác, nhưng vẫn cần chỉ rõ giới hạn chứng minh của mỗi bước.

| Kết quả muốn xác nhận | Điều kiện hàng và công việc | Căn cứ tối thiểu trong ví dụ | Thiếu hoặc mâu thuẫn thì làm gì? |
|---|---|---|---|
| Đã nhận vào mạng | Kiện thuộc yêu cầu được chấp nhận, đã xuất trình và bên nhận đồng ý nhận giữ | Dòng bàn giao đúng kiện, bên giao/nhận, thời điểm, tình trạng | Ghi phạm vi thực nhận; kiện chưa có để chờ nhận hoặc xác minh, không nhận theo kế hoạch |
| Đã bàn giao chặng đi | Đúng kiện được giao cho bên thực hiện chặng, bên nhận chấp nhận theo phương thức đã thống nhất | Bảng kê kết quả bàn giao và xác nhận bên nhận | Không dùng việc in bảng kê hoặc nhận tuyến để kết luận đã nhận hàng |
| Đã nhận tại điểm đích chặng | Kiện thực tới điểm, được đối chiếu và chấp nhận trong mức kiểm quy định | Kết quả nhận từng kiện hoặc nhận theo vật chứa đủ điều kiện | Ghi thiếu/thừa/hỏng riêng; không chặn kiện tốt chỉ để ép nhận đủ cả danh sách |
| Đang thực hiện lần giao | Có phân công hiệu lực, nhân viên đã nhận đúng kiện và bắt đầu công việc theo quy tắc | Liên kết kiện–lần giao, nhận giữ và mốc bắt đầu được xác nhận | Chỉ có lịch giao thì giữ “đã lên kế hoạch”, không tăng lượt thực hiện |
| Đã giao người nhận | Phần hàng được chấp nhận bởi người đủ điều kiện; đạt điều kiện dịch vụ liên quan | POD đúng kiện/lần giao/người nhận và khoản thu nếu điều kiện bàn giao yêu cầu | Chờ xác minh hoặc ghi kết quả chưa giao có lý do; không dùng chữ ký không rõ phạm vi |
| Lần giao không thành công | Có một lượt thực hiện được công nhận nhưng không đủ điều kiện giao | Lý do, phạm vi kiện, chứng cứ theo chính sách và bên tiếp tục giữ | Không biến lỗi đồng bộ thành một lần giao thất bại; giao người xử lý bước tiếp |
| Đã nhận hoàn | Luồng hoàn đã tới đích và bên được chỉ định nhận đúng phần hàng | Biên bản nhận hoàn theo kiện, tình trạng và sai lệch | Giữ đang hoàn hoặc chờ xác minh; phê duyệt hoàn chưa đủ để đóng |
| Đã đối chiếu bước nộp COD | Khoản thu hợp lệ được đối chiếu với tiền thực nhận đúng đợt | Tham chiếu khoản thu, bảng kê, xác nhận quỹ và xử lý chênh lệch | Mở sai lệch tiền; không sửa POD hoặc số thực thu để cân bảng kê |

Giao hàng COD trong ví dụ yêu cầu nhận hàng và thanh toán theo phân bổ đã chốt. Nếu phát hiện sau đó nhân viên đã bàn giao hàng nhưng thiếu bằng chứng thu, không làm biến mất sự thật hàng đã giao. Cần mở ngoại lệ bàn giao không đạt điều kiện và xác minh cả hàng lẫn tiền; trạng thái dữ liệu phải thể hiện điều đã biết thay vì ép tình huống về một luồng lý tưởng.

### Luồng quyết định chung

```mermaid
flowchart TD
    A["Nhận đề nghị xác nhận một kết quả"] --> B["Xác định đối tượng, phạm vi và công đoạn"]
    B --> C["Đối chiếu hàng thực tế cùng bằng chứng"]
    C --> D{"Đủ căn cứ đúng phạm vi?"}
    D -->|Chưa| E["Giữ chờ xác minh và giao người xử lý"]
    D -->|Đủ| F["Kiểm thẩm quyền, điều kiện và hiệu lực"]
    F --> M{"Đạt điều kiện và đúng quyền?"}
    M -->|Không| N["Chặn hiệu lực, nêu lý do và hướng xử lý"]
    N --> L
    M -->|Có| G{"Có trùng hoặc xung đột?"}
    G -->|Trùng hợp lệ| H["Trả kết quả cũ, không tăng hiệu lực"]
    G -->|Xung đột| I["Khoanh kết quả tranh chấp và xác minh"]
    G -->|Không| J["Chấp nhận kết quả đúng phần hàng"]
    J --> K["Tổng hợp cấp trên và nghĩa vụ còn mở"]
    K --> L["Lưu căn cứ, phiên bản và dấu vết quyết định"]
    E --> L
    H --> L
    I --> L
```

Sơ đồ mô tả quyết định nghiệp vụ, không quy định cách triển khai phần mềm. Một hệ thống có thể tự kiểm một phần điều kiện, nhưng không được coi việc có dữ liệu vào là đã hoàn tất toàn bộ cổng kiểm.

## 5. Hồ sơ quyết định phải chỉ ra phần chưa đủ căn cứ

Thay vì thông báo “không chuyển được”, hồ sơ vận hành nên đủ để người ca sau tiếp tục:

| Trường thông tin | Ví dụ ghi có ích |
|---|---|
| Đề nghị và phạm vi | Xác nhận nhận K-C tại BC-D, chặng CX-52 |
| Trạng thái đã xác nhận trước đó | K-C đã bàn giao cho tuyến CX-52; BC-D chưa xác nhận nhận |
| Sự việc được báo | Nhân viên điểm đích báo chưa thấy kiện tại khu dỡ |
| Bằng chứng có | BG-02 dự kiến ba kiện; thực nhận A/B; không có dòng nhận C |
| Kết luận được phép | BC-D nhận A/B; mở sai lệch thiếu C tại lần nhận |
| Điều chưa được kết luận | C đã mất; BC-D đã nhận C; người giữ cuối cùng chắc chắn đang có C |
| Chủ thể và hành động | Điều phối chặng đối chiếu giao–nhận; BC-D kiểm khu dỡ; giữ liên kết hồ sơ |
| Điều kiện đóng | Xác minh vị trí và ghi nhận xử lý với chứng từ bổ sung, hoặc có quyết định ngoại lệ đúng thẩm quyền |

Cần tách **người đang chịu trách nhiệm xử lý hồ sơ** với **người giữ hàng đã được xác nhận**. Người điều phối được giao truy tìm không vì vậy trở thành người đang cầm kiện.

Chứng từ đến sau phải liên kết với hồ sơ cũ. Nếu K-C được tìm thấy trên xe, giao vào điểm và được nhận lúc 14:00, ghi mốc thực tế 14:00. Không sửa lại biên bản 12:00 thành “đã nhận đủ từ đầu” để xóa chênh lệch; sửa như vậy làm mất khoảng thời gian và đầu mối của sai lệch.

## 6. Ví dụ hoàn chỉnh: nhận thiếu, giao một phần và đối chiếu tiền

### 6.1. Dữ kiện và chính sách đã chốt

Tình huống sử dụng hai ngày giả định D1 và D2, cùng múi giờ UTC+07:00. Tất cả số tiền là đồng Việt Nam.

- Đơn `DH-550` gồm ba phần hàng đóng thành ba kiện `K-A`, `K-B`, `K-C`.
- Vận đơn `VD-550` tham chiếu đúng ba kiện; không phát sinh tách/gộp trong tình huống.
- Phân bổ COD được chấp thuận: A **300.000**, B **450.000**, C **250.000**, tổng **1.000.000**.
- Được giao riêng từng kiện; chỉ thu phần COD của kiện khách chấp nhận. Phí vận chuyển trả riêng, không khấu trừ từ các số COD trên.
- Nhận tại điểm được xác nhận từng kiện; không lấy danh sách dự kiến làm xác nhận thực nhận.
- Một lần giao chỉ thuộc một kiện trong ví dụ. POD phải gắn đúng kiện/lần giao và người nhận đủ điều kiện.
- Với kiện khách từ chối, nhân viên báo kết quả, đưa kiện về điểm và xin chỉ dẫn. Chủ hàng có quyền chấp thuận hoàn; điểm hoàn chỉ đóng luồng khi có xác nhận thực nhận.
- Thiết bị có thể lưu chứng từ khi mất mạng. Bản gửi lại cùng sự kiện không tạo thêm hiệu lực; bằng chứng được xác minh trước khi công nhận kết quả.

### 6.2. Nhật ký sự việc và quyết định theo từng bước

| Mốc | Hàng thực tế và chứng từ | Kết quả được chấp nhận | Phần còn mở hoặc kết luận bị chặn |
|---|---|---|---|
| D1 08:00 | Điểm nguồn nhận đủ A/B/C từ chủ hàng theo `BG-01` | Ba kiện đã vào mạng, đúng phạm vi nhận | Chưa có kiện nào giao người nhận |
| D1 09:00 | Tuyến `CX-52` nhận đủ ba kiện theo `BG-02-DI` | Nhận giữ chặng của CX-52 được xác nhận | Chưa được coi BC-D đã nhận |
| D1 12:00 | BC-D kiểm tại khu dỡ và chấp nhận A/B theo `BG-02-DEN`; C chưa xuất trình | A/B đã nhận tại BC-D; hồ sơ `SL-C-01` cho C | Không tự nhận C, không kết luận C bị mất hoặc ai phải bồi thường |
| D1 12:30 | Nhân viên `NV-07` nhận A/B theo `BG-PHAT-01`, bắt đầu `LG-A-01`, `LG-B-01` | A/B đang thực hiện hai lần giao tương ứng | C chưa được giao NV-07 |
| D1 13:00 | Khách nhận A, trả 300.000; `POD-A-01` và khoản `TH-A-01` lưu trên thiết bị mất mạng | Sự việc ngoài thực địa: A đã được nhận, tiền đã thu | Tại máy chủ chưa có bộ bằng chứng này; chưa thể tự hiện kết quả đã xác minh |
| D1 13:20 | Khách từ chối B; `LG-B-01` ghi lý do; NV-07 vẫn giữ B, chưa thu tiền B | Lần giao B không thành công sau khi chứng cứ được kiểm | Chưa có kết quả đã hoàn; không có 450.000 tiền đã thu của B |
| D1 14:00 | CX-52 tìm C còn trên xe, giao vào BC-D; `BG-C-BO-SUNG` xác nhận nhận C lúc 14:00 | C đã nhận tại BC-D; SL-C-01 có kết quả xử lý | Không ghi ngược rằng BC-D đã nhận C từ 12:00 |
| D1 14:30 | Thiết bị gửi POD-A-01/TH-A-01 và kết quả B; kiểm đúng mã, phân công, người nhận và chứng từ | A đã giao lúc 13:00; TH-A-01 thực thu 300.000; LG-B-01 thất bại | Không lấy giờ 14:30 thay giờ giao thực tế; chưa đối chiếu nộp tiền |
| D1 15:00 | NV-07 trả B tại BC-D theo `BG-B-VE`; chủ hàng duyệt hoàn đúng B qua `QH-B-01` | BC-D nhận lại B; yêu cầu hoàn được duyệt | B chưa rời BC-D trên chặng hoàn, chưa là đã nhận hoàn |
| D1 15:20 | `NV-08` nhận C, bắt đầu `LG-C-01` có căn cứ | C đang thực hiện lần giao | Không tăng số lần giao của A hoặc B |
| D1 16:00 | Khách nhận C, trả 250.000; `POD-C-01` và `TH-C-01` hợp lệ | C đã giao; thực thu C là 250.000 | Vận đơn có hai kiện giao và một kiện chờ hoàn, không phải ba kiện giao |
| D1 17:00 | Gửi lại cùng sự kiện giao A, nội dung không đổi | Trả kết quả đã ghi, giữ một POD và khoản thu A | Không cộng thêm 300.000 hoặc thêm một lần giao |
| D1 17:05 | Bản tin bắt đầu LG-A-01 lúc 12:30 mới đến | Bổ sung lịch sử có liên kết BG-PHAT-01 | Không hạ A về đang giao; không sửa kết quả POD-A-01 |
| D1 18:00 | Quỹ xác nhận nhận 290.000 từ NV-07 và 250.000 từ NV-08; bảng kê `BK-NOP-01` | Thực nhận nộp 540.000 so với thực thu 550.000 | Mở thiếu nộp 10.000 ở phần NV-07; không coi 450.000 của B là tiền đã thu bị thiếu |
| D2 08:00 | Chặng hoàn nhận B từ BC-D theo `BG-HOAN-DI` | B đang chuyển hoàn, bên nhận giữ được xác nhận | QH-B-01 và xuất chặng vẫn chưa là đích nhận hoàn |
| D2 10:00 | Chủ hàng nhận B theo `BG-HOAN-DEN`, tình trạng khớp phạm vi kiểm | B đã nhận hoàn; đóng phần vận hành hoàn B | Không kết luận mọi xử lý thương mại hoặc phí đã xong |
| D2 11:00 | NV-07 nộp bổ sung 10.000, quỹ xác nhận và liên kết khoản thiếu | Bước nộp của hai khoản thu đã khớp 550.000 | Chưa có chứng từ chuyển tiền cho chủ hàng; không ghi đã chuyển |

Tại D1 13:10, hệ thống có thể chỉ biết A đang giao vì chưa nhận được POD. Báo cáo cần nêu thời điểm chốt và tình trạng cập nhật, không khẳng định “A chắc chắn chưa giao”. Khi xác minh được chứng từ lúc 14:30, lịch sử ghi cả giờ giao 13:00 và giờ hệ thống biết/tiếp nhận. Đây là bổ sung căn cứ, không phải tạo lần giao thứ hai.

### 6.3. Sản phẩm đầu ra: bảng kết quả cuối và những nghĩa vụ còn mở

Tại D2 11:05, sau khi các bằng chứng nêu trên được xác minh:

| Phạm vi | Kết quả hàng | Kết quả tiền | Căn cứ chính |
|---|---|---|---|
| K-A / LG-A-01 | Đã giao; một lần giao hợp lệ | Đã thu 300.000; nộp 290.000 rồi bổ sung 10.000 | POD-A-01, TH-A-01, BK-NOP-01 và xác nhận bổ sung |
| K-B / LG-B-01 | Một lần giao thất bại; kiện sau đó nhận hoàn | Chưa từng thu 450.000; không có khoản nộp COD từ B | Kết quả từ chối, BG-B-VE, QH-B-01, hai biên bản hoàn |
| K-C / LG-C-01 | Nhận BC-D lúc 14:00; sau đó giao thành công | Đã thu và nộp 250.000 | BG-C-BO-SUNG, POD-C-01, TH-C-01, bảng kê nộp |
| VD-550 | Kết quả hỗn hợp: giao A/C, nhận hoàn B | Thực thu 550.000; bước nộp khớp 550.000 | Tổng hợp đúng ba kiện và hai khoản thu |
| DH-550 | Phần A/C đã giao, phần B nhận hoàn; xử lý thương mại theo chính sách riêng | Không còn chênh lệch ở bước nộp đã xét | Chưa có bằng chứng để nói tiền đã chuyển chủ hàng |

Phép đối chiếu tại D1 18:00:

- COD được phân bổ trong yêu cầu: `300.000 + 450.000 + 250.000 = 1.000.000`.
- Tiền thực thu có căn cứ: `300.000 + 250.000 = 550.000`.
- Tiền quỹ thực nhận: `290.000 + 250.000 = 540.000`.
- Thiếu nộp cần xử lý: `550.000 − 540.000 = 10.000`.
- Phần 450.000 của B là COD kế hoạch cho hàng không được nhận, **không phải** 450.000 đã thu rồi thất thoát.

Không gộp thiếu hàng tại lần nhận C, kết quả từ chối B và thiếu tiền nộp A thành một sự cố chung. Chúng có căn cứ, người xử lý và điều kiện đóng khác nhau.

### 6.4. Bốn lựa chọn thiết kế tạo nên kết quả trên

1. **Xác nhận theo kiện:** BC-D nhận A/B được mà không phải chờ C, đồng thời không che khuất C chưa nhận. Số kiện dự kiến và số kiện thực nhận luôn có cột riêng.
2. **Tách lệnh khỏi sự việc:** QH-B-01 chỉ cho phép hoàn. Trạng thái B đi qua chờ thực hiện, đang hoàn và nhận hoàn theo các bằng chứng khác nhau.
3. **Tách hiệu lực khỏi thứ tự nhận dữ liệu:** POD và bản tin ra phát của A được xét theo cùng lần giao, thời điểm và phạm vi. Bản gửi lại không làm nhân đôi kết quả.
4. **Tách giao hàng khỏi luồng tiền:** A/C vẫn là đã giao trong khi thiếu nộp 10.000 đang mở. B không tạo khoản đã thu; nộp đủ không tự đóng mốc chuyển tiền.

**Nhánh biên độc lập:** Nếu sau khi đóng kết quả A xuất hiện POD khác cùng mã sự kiện nhưng ghi COD 350.000, không cộng thêm 350.000 và không sửa TH-A-01 thành số mới. Đưa bản tin vào hồ sơ xung đột; đối chiếu chứng từ, nhân viên và người nhận theo thẩm quyền. Nếu phát hiện sai số thực sự, tạo hồ sơ điều chỉnh có liên kết, giữ bản gốc và đánh giá tác động tới bảng kê. Nhánh này không được cộng vào số liệu chính của ví dụ.

## 7. Điều kiện nghiệm thu cần quan sát được trên hồ sơ

Các tiêu chí sau là đầu ra phân tích cho mạng giả định, không phải kiểm tra kỹ thuật phần mềm đơn thuần.

| Mã | Dữ kiện khi nghiệm thu | Kết quả phải quan sát được |
|---|---|---|
| NT-01 | Bảng kê dự kiến A/B/C, thực nhận chỉ A/B | Chỉ A/B có kết quả nhận; C có sai lệch riêng, không bị biến thành đã nhận đủ |
| NT-02 | C được nhận bằng chứng bổ sung lúc 14:00 | Hiện đúng mốc 14:00 và liên kết hồ sơ cũ; biên bản 12:00 không bị sửa thành nhận đủ |
| NT-03 | NV-07 có phân công nhưng chưa nhận kiện | Không công nhận đã bắt đầu chỉ từ phân công; nêu bước nhận giữ còn thiếu |
| NT-04 | POD-A-01 chỉ bao phủ A | Chỉ A được giao; tổng hợp vận đơn còn phản ánh B/C tại mốc xét |
| NT-05 | LG-B-01 thất bại và QH-B-01 được duyệt | Một lần giao thất bại, một lệnh hoàn; chưa có kết quả đích nhận hoàn |
| NT-06 | Cùng sự kiện giao A được gửi lại hai lần không đổi | Vẫn một kết quả và một khoản TH-A-01; có thể truy bản gửi lại |
| NT-07 | Bản ra phát A đến sau POD nhưng xảy ra trước | Lịch sử bổ sung đúng mốc; A không quay về đang giao |
| NT-08 | Cùng định danh sự kiện có nội dung tiền khác | Kết quả xung đột chờ xác minh, không thay hoặc cộng tự động |
| NT-09 | Thực thu 550.000, thực nộp 540.000 | Mở đúng thiếu nộp 10.000; không đổi kết quả giao hoặc gọi 450.000 của B là thiếu nộp |
| NT-10 | Đích hoàn mới xác nhận B trong phạm vi hai kiện dự kiến hoàn | Chỉ B được ghi nhận hoàn; phần còn lại không được suy thành đã hoàn |
| NT-11 | Không có chứng từ chuyển tiền chủ hàng | Không hiện hoàn tất chuyển tiền chỉ vì đã khớp bước nộp |
| NT-12 | Người không có quyền đề nghị giảm COD | Giữ yêu cầu bị chặn/chờ duyệt có lý do; không sửa số tiền nền để hợp thức hóa giao |

Đối với NT-10, dữ kiện hai kiện dự kiến là một ca nghiệm thu độc lập, không bổ sung một kiện thứ tư vào ví dụ VD-550. Mỗi ca cần có bộ dữ liệu và thời điểm chốt rõ ràng để tránh kiểm nhầm phạm vi.

## 8. Xử lý sửa sai mà không làm mất chuỗi bằng chứng

Một mô hình tốt không coi trạng thái cuối là không thể thay đổi trong mọi hoàn cảnh. POD có thể bị gắn sai kiện, nhân viên có thể xác nhận nhầm hoặc người nhận có thể tranh chấp. Nhưng sửa sai cần là một nghiệp vụ có căn cứ, không phải ghi đè kết quả bằng nhãn bất kỳ.

Quy trình sửa sai cần chỉ rõ:

1. Kết quả nào bị tranh chấp và bằng chứng nào mâu thuẫn với nó.
2. Ai có quyền tạm chặn việc dùng kết quả đó cho công việc tiếp theo.
3. Phần hàng thực tế đang ở đâu hoặc chưa xác định, ai chịu trách nhiệm xác minh.
4. Quyết định sửa hiệu lực gì, áp dụng từ đâu và tác động tới nhận giữ, lần giao, tổng hợp vận đơn cùng COD nào.
5. Cách liên kết bản gốc, bản sửa và lý do để người ca sau giải thích được lịch sử.

Ví dụ, phát hiện POD-A-01 thực chất thuộc một kiện khác thì không chỉ đổi A về “đang giao” và kết thúc. Cần khoanh kết quả A chưa đáng tin, tìm kiện thực tế, xác định POD đúng đối tượng, xử lý khoản thu đã liên kết và xem lại báo cáo đã phát hành. Nếu khách thật đã nhận A nhưng ảnh gắn nhầm, cách xử lý có thể là bổ sung bằng chứng hợp lệ thay vì phủ nhận việc nhận hàng.

Không tự tạo sự kiện xuất kho, nhận chặng hoặc thu tiền để lấp khoảng trống. Một hồ sơ “đủ các dòng nhưng không có sự việc” nguy hiểm hơn một hồ sơ còn thiếu được đánh dấu rõ và có người xử lý.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Cứ có bản quét mới thì thay trạng thái hiện tại | Quét muộn làm hành trình đi lùi; nguồn không hợp lệ vẫn tạo kết quả | Xét đúng công đoạn, thời điểm, quyền và bằng chứng; phân biệt lưu lịch sử với hiệu lực hiện tại |
| Nhận đủ theo bảng kê mà chưa kiểm hàng | Kiện chưa xuất trình bị mất khỏi danh sách cần truy tìm | Ghi riêng dự kiến, thực nhận, chấp nhận và sai lệch từng phạm vi |
| Có một POD thì đóng cả vận đơn | Kiện chưa giao hoặc chờ hoàn không còn công việc rõ ràng | POD bao phủ kiện nào thì xác nhận kiện đó; tổng hợp từ toàn phạm vi có hiệu lực |
| Chỉ thiếu chứng từ thì khẳng định hàng chưa được giao | Thông báo trái thực địa và không kích hoạt xác minh phù hợp | Biểu diễn chưa xác minh, giờ dữ liệu và báo cáo thực địa; lấy căn cứ trước khi kết luận |
| Quyết định hoàn là đã hoàn | Kiện còn tại điểm hoặc trên đường nhưng bị đóng trách nhiệm theo dõi | Tách được duyệt, bàn giao chặng hoàn và nhận tại đích hoàn |
| Sửa số COD phải thu cho bằng tiền nộp | Che khuất chênh lệch và không còn lần theo người quản lý tiền | Giữ kế hoạch, thực thu, thực nộp riêng; mở hồ sơ sai lệch có căn cứ |
| Giữ kết quả cuối bằng mọi giá hoặc cho ai cũng sửa kết quả cuối | Bỏ qua POD sai hoặc tạo sửa đổi không kiểm soát | Có nghiệp vụ tranh chấp/sửa sai, thẩm quyền và lịch sử liên kết rõ ràng |

## Bài thực hành

Các bài độc lập, sử dụng dữ kiện riêng, không cộng số tiền hoặc số kiện vào ví dụ VD-550.

### Bài 1. Chốt phạm vi nhận tại cửa kho

Bảng kê `BK-71` có K1, K2, K3. Điểm đích có biên bản chấp nhận K1/K2 lúc 10:00. K3 có bản quét đọc mã tại cổng lúc 09:50 nhưng chưa có xác nhận công đoạn nhận; tài xế báo kiện có thể còn trên xe. Chính sách ca này xác nhận theo từng kiện sau đối chiếu và chấp nhận, không suy nhận giữ từ quét cổng.

Lập bảng gồm kết quả được phép, kết luận chưa được phép và công việc cần giao cho K1/K2/K3. Nêu bằng chứng nào đủ để chuyển K3 và cách ghi thời gian nếu chỉ xác nhận nhận lúc 11:10.

### Bài 2. POD tới trước bản tin ra phát

K9 có phân công `LG-09` và biên bản nhân viên nhận giữ lúc 14:00. POD đúng K9/LG-09 ghi khách nhận lúc 15:00, đồng bộ 16:00 và đã được xác minh theo chính sách. Bản tin bắt đầu ra phát xảy ra 14:10 nhưng tới máy chủ 16:05. Lúc 16:10, cùng sự kiện POD lại được gửi, nội dung không đổi. COD của K9 là 180.000; có một khoản thực thu được xác nhận 180.000.

Viết quyết định cho ba lần tiếp nhận dữ liệu lúc 16:00, 16:05 và 16:10. Chỉ rõ số lần giao, số khoản thu và thông tin nào được bổ sung thay vì thay trạng thái hiện tại.

### Bài 3. Không lấy thiếu nộp để đảo kết quả giao

Vận đơn X có hai kiện X1/X2, được giao riêng. X1 có POD hợp lệ, thực thu 420.000; X2 từ chối nhận, chưa thu COD kế hoạch 280.000, đang chờ phê duyệt hoàn tại điểm phát. Quỹ mới xác nhận nộp 400.000 của khoản X1. Một nhân viên đề nghị đổi X1 thành “chưa giao” cho tới lúc nộp đủ và đồng thời đánh dấu X2 đã hoàn để đóng vận đơn.

Lập kết quả hàng, kết quả tiền, hai hồ sơ cần tiếp tục xử lý và ba điều kiện nghiệm thu giúp ngăn đề nghị trên. Tính đúng khoản thiếu nộp và giải thích vì sao không cộng 280.000 vào thiếu nộp.

### Bài 4. Thiết kế xử lý một kết quả đang bị tranh chấp

Kiện K-R có một lần giao LG-R-01. Theo chính sách của ca học tập, POD phải xác định đúng kiện, lần giao và người nhận; nhân viên nhập liệu không có quyền duyệt hoàn. Bản tin E-81 của thiết bị TB-05 được chấp nhận lúc 15:10: khách nhận K-R lúc 15:00, POD-R-01 đã xác minh và khoản TH-R-01 thực thu 260.000 đồng.

Lúc 16:00, cùng nguồn gửi lại **đúng định danh E-81** nhưng nội dung đổi thành “khách từ chối, chưa thu tiền”. Chưa có kết luận về nguyên nhân khác biệt. Lúc 16:05, nhân viên nhập liệu đề nghị ghi K-R “đã hoàn” và xóa khoản thu để khớp bản tin mới. Đến 17:00, người có thẩm quyền xác minh người nhận, POD gốc và khoản thu; kết luận bản 16:00 được điền nhầm mẫu, kết quả giao và thực thu ban đầu đúng. Chưa có bảng kê hoặc xác nhận nộp tiền trong ca này.

Lập hồ sơ đầu ra gồm: (a) bảng quyết định ở mốc 16:15 và sau kết luận 17:00, tách hàng, tiền và chứng từ; (b) người xử lý và căn cứ cần giữ; (c) bốn tiêu chí nghiệm thu để không ghi đè kết quả theo bản đến sau, không hoàn giả và vẫn giải quyết được tranh chấp. Không tự tạo khoản nộp, khoản hoàn tiền hoặc lần giao mới.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

1. **Bài 1:** Kết quả nhận phải bám phạm vi biên bản chấp nhận, không bám danh sách BK-71 hoặc bản quét cổng:

   | Phạm vi | Kết quả được phép | Kết luận chưa được phép | Công việc tiếp theo |
   |---|---|---|---|
   | K1/K2 | Nhận tại điểm lúc 10:00 theo biên bản | Đã kiểm đủ hàng bên trong nếu biên bản không xác nhận mức kiểm này | Lưu biên bản, tiếp tục công đoạn theo quy tắc của điểm |
   | K3 | Có quan sát đọc mã ở cổng; chưa có căn cứ nhận theo chính sách | Đã nhận tại kho, đã mất hoặc bên nào gây mất | Điều phối chặng và người nhận kho đối chiếu vị trí, phạm vi bàn giao và tình trạng kiện |

   Khi xuất trình đúng K3, đối chiếu và được bên nhận có quyền chấp nhận lúc 11:10, ghi mốc nhận 11:10 cùng chứng từ bổ sung và liên kết hồ sơ sai lệch. Không sửa biên bản 10:00 thành nhận đủ vì như vậy xóa khoảng thời gian chưa được xác nhận.

2. **Bài 2:** 16:00 chấp nhận kết quả giao lúc 15:00 từ POD hợp lệ; 16:05 thêm mốc 14:10 cho cùng LG-09, không kéo lùi; 16:10 trả kết quả cũ và không tăng hiệu lực. Có một lần giao LG-09 và một khoản thu 180.000. Giờ hệ thống nhận dữ liệu được giữ riêng với giờ sự việc; chưa có dữ kiện để công nhận tiền đã nộp.
3. **Bài 3:** X1 đã giao, thực thu 420.000; bước nộp thiếu `420.000 − 400.000 = 20.000`. X2 chưa giao, đang chờ quyết định hoàn, chưa nhận hoàn. Giữ hồ sơ thiếu nộp 20.000 và hồ sơ xử lý phần hàng X2. Tiêu chí cần có: thiếu nộp không đảo POD hợp lệ; chỉ phê duyệt đúng quyền mới mở thực hiện hoàn; chỉ xác nhận tại đích mới là đã nhận hoàn. COD 280.000 của X2 chưa được thu nên không phải tiền do người thu đang thiếu nộp.

4. **Bài 4:** Ở mốc 16:15, đây là xung đột cùng định danh chứ không phải bản gửi lại tương đương. Giữ bản gốc và bản mâu thuẫn; đánh dấu kết quả liên quan đang chờ xác minh theo chính sách, không tự chọn bên nào là sự thật mới. K-R không có chứng từ nhận hoàn, nhân viên đề nghị cũng không có quyền duyệt hoàn, nên không được đổi thành đã hoàn hoặc xóa TH-R-01.

   | Mốc chốt | Hàng và lần giao | Tiền | Chứng từ và phần việc |
   |---|---|---|---|
   | 16:15 | Kết quả giao đã được xác nhận trước đó có tranh chấp; vị trí thực địa cần được kiểm chứng, không tự suy khách đã trả hàng | Giữ khoản thực thu 260.000 đang có căn cứ và gắn hồ sơ xung đột; chưa có căn cứ sửa, nộp hoặc hoàn tiền | Lưu hai bản E-81, POD-R-01, phân công LG-R-01 và đề nghị 16:05 bị chặn; giao người có quyền xác minh |
   | Sau kết luận 17:00 | Xác nhận giữ kết quả K-R đã giao trong LG-R-01; không phát sinh lần giao mới | Giữ một TH-R-01 thực thu 260.000; bước nộp chưa có căn cứ xác nhận | Liên kết kết luận xác minh với hai bản E-81, ghi bản 16:00 không có hiệu lực nghiệp vụ do điền nhầm; lưu người quyết định và lý do |

   Hồ sơ do người có thẩm quyền xử lý kết quả giao chủ trì; bộ phận tiền đối chiếu riêng khi có chứng từ nộp. Nhân viên nhập liệu cung cấp bản gốc và báo cáo thao tác, không tự duyệt kết quả. Bốn tiêu chí nghiệm thu có thể viết:
   - Khi cùng nguồn/định danh E-81 có nội dung khác, hệ thống mở hoặc nối hồ sơ xung đột và giữ cả hai nội dung, không thay POD/khoản thu bằng bản nhận sau.
   - Khi người không có quyền đề nghị đã hoàn mà không có chứng từ đích nhận hoàn, hiệu lực bị chặn và lưu lý do; không tạo sự kiện hoàn.
   - Khi kết luận 17:00 đủ thẩm quyền và căn cứ, hồ sơ thể hiện vì sao giữ kết quả ban đầu và vì sao bản 16:00 không có hiệu lực; bản gốc vẫn truy được.
   - Sau xử lý vẫn chỉ có một LG-R-01 và một khoản thực thu 260.000; chưa có chứng từ nộp thì không hiển thị đã nộp, không tạo hoàn tiền. Điều này bảo toàn sự việc đã kiểm chứng mà vẫn cho phép sửa lỗi dữ liệu có kiểm soát.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao quét mã một vật chứa niêm phong không mặc nhiên chứng minh đã kiểm từng kiện con?
2. Khi thiếu POD, vì sao “chưa xác minh giao thành công” khác với “đã xác nhận giao thất bại”?
3. Một quy tắc chuyển trạng thái cần ghi thẩm quyền ở cấp nào để tránh dùng quyền của cơ sở này cho cơ sở khác?
4. Nếu hai lần giao thật có cùng kiện, người thực hiện và lý do thất bại, vì sao chỉ so nội dung hiển thị không đủ để loại trùng?
5. Khi nhận bổ sung một kiện sau lần bàn giao thiếu, phải giữ gì để người ca sau thấy được khoảng sai lệch cũ?
6. Vì sao đối chiếu nộp COD đã khớp vẫn chưa cho phép kết luận tiền đã chuyển cho chủ hàng?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Vật chứa và từng kiện là hai mức kiểm khác nhau. Chỉ có thể suy kết quả xuống kiện theo chính sách đã chốt khi biết danh sách thành phần có hiệu lực, điều kiện niêm phong và mức kiểm; nếu chưa mở/đếm thì không ghi rằng từng kiện đã được kiểm độc lập.
2. Thiếu POD là thiếu căn cứ của kết luận giao, còn thất bại là kết quả của một lần thực hiện cần lý do và chứng cứ riêng. Hàng có thể đã giao trong lúc thiết bị mất mạng; cần xác minh, không biến lỗi dữ liệu thành một lần thất bại giả.
3. Quyền phải gắn với vai trò/người, cơ sở hoặc nhiệm vụ, phạm vi đối tượng và thời điểm hiệu lực. Tên vai trò “nhân viên kho” đơn lẻ không chứng minh người đó có quyền nhận kiện ở mọi điểm hoặc đổi COD của mọi nhiệm vụ.
4. Nội dung giống nhau có thể thuộc hai lượt thực hiện độc lập. Cần căn cứ định danh lần giao và sự kiện, nguồn cùng liên kết nghiệp vụ; chỉ bản gửi lại tương đương của cùng sự kiện mới được xử lý không tăng hiệu lực.
5. Giữ kết quả nhận thiếu ban đầu, phạm vi và thời điểm của chứng từ bổ sung, liên kết hồ sơ sai lệch cùng kết luận xử lý. Nhờ đó không sửa ngược lịch sử thành nhận đủ từ đầu và vẫn giải thích được bên nào cần xác minh trong khoảng trống.
6. Đối chiếu nộp xác nhận tiền từ người thu đến bên nhận tiền của bước đó. Chuyển chủ hàng là nghĩa vụ và chứng từ tiếp theo; không có căn cứ của bước chuyển thì chỉ chốt phần nộp đã xác nhận, không kéo theo kết luận tiền đã đến chủ hàng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kết quả chuyển nêu đúng đối tượng và phạm vi kiện/lần giao/khoản thu, không chỉ ghi một nhãn chung cho toàn đơn.
- [ ] Bảng kê dự kiến được tách khỏi số hàng thực nhận; nhận một phần không tự chốt đủ phần còn thiếu.
- [ ] Mức kiểm chứng từ thể hiện rõ nhận vật chứa, nhận kiện hay kiểm nội dung, không suy quá phạm vi đã kiểm.
- [ ] Quy tắc nêu sự việc, căn cứ tối thiểu, quyền xác nhận và phiên bản điều kiện dịch vụ áp dụng.
- [ ] Hồ sơ chưa đủ bằng chứng có người xử lý và điều kiện đóng, không bị tự biến thành một lần giao thất bại.
- [ ] POD bao phủ đúng kiện, lần giao và người nhận theo dịch vụ; giao một phần được tổng hợp mà không đóng cả vận đơn.
- [ ] Bản gửi lại không đổi không tăng số lần nhận/giao/khoản thu; bản cùng định danh khác nội dung có đường xử lý xung đột.
- [ ] Bằng chứng đến muộn giữ riêng giờ sự việc và giờ tiếp nhận, không làm trạng thái đi lùi hoặc tạo mốc không có thật.
- [ ] Phê duyệt hoàn, bàn giao chặng hoàn và đích nhận hoàn được nghiệm thu bằng ba loại căn cứ đúng phạm vi.
- [ ] Số COD kế hoạch, thực thu, thực nộp và chuyển chủ hàng được đối chiếu riêng; sửa sai có thẩm quyền và giữ lịch sử.

## 9. Ghi nhớ khi chốt điều kiện chuyển

Đừng hỏi duy nhất “trạng thái tiếp theo là gì?”. Hãy hỏi **sự việc nào đủ để công nhận kết quả này**, **chứng từ chứng minh đúng phạm vi nào**, **ai có quyền xác nhận** và **điều gì vẫn chưa biết**. Một trạng thái chính xác có thể đi cùng ngoại lệ còn mở; không cần sửa sự thật hàng hoặc tiền để làm màn hình trông đã hoàn tất.

Tại các điểm bàn giao, phân biệt dự kiến với thực nhận. Tại lần giao, phân biệt phân công với thực hiện và POD theo kiện. Tại luồng hoàn, phân biệt quyết định với nhận hoàn. Tại COD, phân biệt kế hoạch với thực thu, thực nộp và chuyển tiền. Giữ những ranh giới này sẽ làm cho quét trùng, bản tin đến muộn và mất kết nối trở thành các trường hợp có quy tắc xử lý thay vì nguyên nhân phá vỡ toàn bộ hành trình.

## Tài liệu tham khảo

- [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/): tra cứu mô hình sự kiện, thời điểm sự việc và các trường bối cảnh khi đối chiếu dữ liệu theo dõi. Bộ điều kiện chuyển trạng thái và quy tắc COD trong bài là thiết kế minh họa riêng, không phải quy tắc do EPCIS ban hành.
- [GS1 — Core Business Vocabulary Standard](https://ref.gs1.org/standards/cbv/): đối chiếu ý nghĩa các bước nghiệp vụ và tình trạng khi các bên thống nhất từ vựng trao đổi. Không gán cùng một từ “nhận” cho mọi quan sát, hoạt động kiểm nhận và thỏa thuận chấp nhận hàng mà bỏ qua định nghĩa công đoạn.
- [UNECE — White Paper on Integrated Track and Trace for Multimodal Transportation](https://unece.org/trade/publications/white-paper-integrated-track-and-trace-multimodal-transportation-ecetrade466): tham khảo bối cảnh truy vết qua nhiều mắt xích và liên kết định danh giữa thương mại với vận chuyển; không thay thế biên bản thực địa hoặc chính sách nhận/giao của doanh nghiệp.
