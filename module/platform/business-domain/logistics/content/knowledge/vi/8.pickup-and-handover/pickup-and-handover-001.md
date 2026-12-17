# Xác nhận đúng người gửi, đúng đơn và đúng địa điểm lấy hàng

> Đến đúng số nhà và quét được một nhãn chưa chứng minh nhân viên đang nhận đúng phần hàng từ người có quyền bàn giao. Việc xác nhận tại điểm lấy phải nối được người thực giao, yêu cầu đang có hiệu lực, từng kiện thực nhận và vị trí bàn giao; ba kết quả đối chiếu này không thay thế cho nhau.

## Mục tiêu học tập

- Phân biệt người liên hệ, người có quyền bàn giao và người được sửa chỉ dẫn hoặc COD.
- Đối chiếu đúng tập mã kiện với yêu cầu, chủ hàng và phiên bản nhiệm vụ trước khi ký nhận.
- Xác minh cơ sở, cổng bàn giao và hiệu lực thay đổi địa điểm theo từng phần hàng.
- Lập kết quả nhận tách có bằng chứng, bên giữ và công việc tiếp cho phần chưa nhận.
- Kiểm chứng nhật ký ngoại tuyến, bản tin trùng hoặc đến muộn mà không tạo nhận giữ hay khoản thu giả.

## Bối cảnh và phạm vi

Một kho dùng chung có thể phục vụ nhiều chủ hàng, một chủ hàng có nhiều điểm xuất, còn người trực tiếp đưa kiện có thể không phải người tạo yêu cầu. Nếu chỉ nhìn tên cửa hàng hoặc số điện thoại, nhân viên có thể lấy nhầm hàng của khách khác, nhận từ người chỉ được phép mở cửa hoặc ký đủ cho ba kiện trong khi chỉ có hai kiện xuất hiện.

Bài học tập trung vào **điều kiện để chấp nhận bàn giao tại điểm lấy**, không xây dựng lại quy trình phân tích nghiệp vụ cơ bản. Những mã, giờ, giới hạn hiệu lực và chính sách ngoại tuyến trong ví dụ là dữ liệu giả định của một dịch vụ học tập. Doanh nghiệp phải chốt các điều kiện thực tế với khách và đơn vị vận hành; không suy chúng thành quy định pháp lý hay quy trình chung của mọi hãng.

## 1. Tách ba câu hỏi trước khi xác nhận đã lấy

Ba câu hỏi cần được trả lời độc lập:

| Trục xác nhận | Câu hỏi nghiệp vụ | Căn cứ cần tìm | Không đủ để thay thế |
|---|---|---|---|
| Người giao | Người đang đưa kiện có quyền bàn giao phần hàng này tại thời điểm này không? | Vai trò đã đăng ký hoặc sự ủy quyền được chấp nhận, phạm vi và hiệu lực | Biết mã vận đơn, mặc đồng phục kho, nghe máy tại số liên hệ |
| Yêu cầu và hàng | Những kiện trước mặt thuộc đúng yêu cầu, đúng chủ hàng và đúng phạm vi được phép lấy không? | Mối liên kết đơn–kiện–vận đơn, nhãn có hiệu lực, danh sách thực nhận | Trùng tên người nhận, cùng số kiện, cùng màu thùng |
| Điểm lấy | Việc bàn giao xảy ra tại điểm được chấp thuận và có thể kiểm chứng không? | Mã cơ sở, cổng/khu bàn giao, địa chỉ, phiên bản chỉ dẫn và ghi nhận thực tế | Đứng trong vòng GPS gần kho, đến đúng đường, gọi được khách |

Điều kiện chấp nhận không phải phép cộng điểm. **Khớp hai trục không bù cho trục thứ ba chưa xác minh.** Ví dụ, đúng kiện và đúng địa chỉ nhưng người giao không có quyền thì chưa đủ điều kiện nhận bình thường. Đúng người giao và đúng kho nhưng mã kiện đang gắn với đơn khác cũng không được ký nhận cho xong chuyến.

Tuy nhiên, thiếu căn cứ không đồng nghĩa người đó gian dối hoặc kiện không thuộc khách. Kết quả đúng có thể là **chờ xác minh có chủ thể xử lý**, trong khi hàng chưa được chuyển nhận giữ. Nếu đơn vị đã cầm giữ để bảo đảm an toàn hoặc vì một tình huống thực tế khác, phải ghi nhận việc giữ tạm riêng; không dùng trạng thái chờ để phủ nhận hàng đã nằm trong quyền kiểm soát của mình.

### Phân biệt các đối tượng được nhắc đến

| Đối tượng | Vai trò trong xác nhận lấy hàng | Ví dụ |
|---|---|---|
| Đơn hàng | Nhu cầu thương mại của khách, có thể thực hiện qua nhiều lần xuất | `DH-7101` gồm hàng A, B, C |
| Kiện hàng | Đơn vị vật lý được kiểm và bàn giao | `K-71A`, `K-71B`, `K-71C` |
| Vận đơn | Phạm vi dịch vụ vận chuyển và các tham chiếu liên quan | `VD-7101` tham chiếu ba kiện |
| Nhiệm vụ/lần đến lấy | Công việc đi đến điểm lấy trong phạm vi và thời gian được giao | `YL-71-1`, `YL-71-2` |
| Lần giao | Lượt thực hiện giao cho người nhận ở chặng cuối | `LG-71-1`, `LG-71-2` |
| Hồ sơ bàn giao | Bằng chứng ai giao, ai nhận những kiện nào tại đâu và khi nào | `BG-LAY-71-1` |

Lần đến lấy không phải lần giao cuối. Việc tách nhiệm vụ lấy còn thiếu cũng không tự làm phát sinh thêm đơn hàng hay nghĩa vụ COD. Vận đơn có ba kiện không biến một lần quét vận đơn thành ba lần xác nhận nhận giữ từng kiện.

## 2. Đúng người gửi không chỉ là đúng tên trên nhãn

### Các vai trò có thể khác người nhau

Trong một giao dịch cần phân biệt ít nhất:

- **Bên yêu cầu dịch vụ:** gửi hoặc xác nhận yêu cầu vận chuyển qua kênh được chấp nhận.
- **Chủ hàng/bên có quyền chỉ dẫn:** có quyền quyết định trong phạm vi thỏa thuận, chẳng hạn cho lấy từng phần hoặc đổi điểm lấy.
- **Đơn vị đang giữ hàng tại nguồn:** kho riêng, kho thuê ngoài hoặc cửa hàng đang kiểm soát kiện trước bàn giao.
- **Người thực giao:** cá nhân kiểm đếm và bàn giao trực tiếp cho nhân viên lấy.
- **Người liên hệ tiếp cận:** giúp tìm đường, mở cổng hoặc gọi người phụ trách; chưa chắc được ký nhận hay sửa chỉ dẫn.

Một người có thể mang nhiều vai trò nhưng hồ sơ phải chỉ ra vai trò nào được dùng cho quyết định nào. Nhân viên bảo vệ được phép cho xe vào không mặc nhiên có quyền xác nhận nội dung ba kiện. Người quản lý kho được quyền xuất hàng cho chủ hàng A không tự có quyền xuất hàng của chủ hàng B trong cùng cơ sở.

### Thông tin ủy quyền cần có phạm vi

Bản ghi quyền bàn giao dùng được trong vận hành cần trả lời:

| Thành phần | Nội dung cần xác định |
|---|---|
| Chủ thể cấp quyền | Bên có quyền ủy quyền theo thỏa thuận dịch vụ, không chỉ người chuyển tiếp tin |
| Người/nhóm được giao | Định danh nội bộ hoặc phương thức đối chiếu đã được chấp nhận |
| Phần việc | Bàn giao hàng, xác nhận số kiện, ký biên bản, đề nghị sửa; không gộp thành “toàn quyền” |
| Phạm vi hàng | Chủ hàng, yêu cầu, tập kiện hoặc loại phạm vi được xác định rõ |
| Địa điểm | Cơ sở và điểm bàn giao được phép nếu có giới hạn theo nơi |
| Hiệu lực | Thời điểm bắt đầu, kết thúc, trạng thái thu hồi hoặc điều kiện hết hiệu lực |
| Nguồn và phiên bản | Kênh đã xác thực, mã hồ sơ và lần sửa để truy lại căn cứ khi có tranh chấp |

Không nhất thiết phải lưu bản chụp giấy tờ cá nhân để thực hiện mọi lần lấy. Phương thức đối chiếu cần phù hợp rủi ro, thỏa thuận và chính sách dữ liệu. Chỉ thu thông tin cần thiết cho việc xác nhận và truy vết; tránh chụp người không liên quan, màn hình khách khác hoặc chứng từ lộ dữ liệu vượt phạm vi.

Nếu phát sinh người giao thay, quy trình phải có đường xác minh với đầu mối đã đăng ký hoặc một kênh có thẩm quyền đã được xác thực. Gọi lại số do chính người lạ vừa cung cấp chỉ xác nhận có người nghe máy, chưa chứng minh người nghe được chủ hàng giao quyền. Tin nhắn có mã đơn cũng chưa đủ để suy quyền đổi điểm lấy hoặc thay giá trị thu hộ.

### Quyền bàn giao hàng khác quyền sửa dữ liệu

Ví dụ, hồ sơ `UQ-71-H` cho phép H bàn giao `K-71A` và `K-71B`, nhưng không cho đổi người nhận hoặc COD. H có thể xác nhận hai kiện đã xuất thực tế. Nếu H nói “thu hộ mỗi kiện giảm 50.000”, nhân viên ghi nhận đề nghị và chuyển đúng đầu mối duyệt; không sửa nghĩa vụ tiền chỉ vì H đang cầm hàng.

Tương tự, quyền bàn giao một kiện không cho phép ký thay kết quả kiểm sâu phần nội dung mà H không được kiểm. Phạm vi chữ ký phải đi cùng phạm vi xác nhận: giao vỏ ngoài một kiện niêm phong khác với xác nhận từng mã hàng bên trong.

## 3. Đúng đơn là khớp danh tính và phạm vi của hàng thực tế

### Không tra đơn bằng một chuỗi mã thiếu ngữ cảnh

Mã tham chiếu khách `00071` có thể xuất hiện ở hai tài khoản hoặc hai nguồn gửi. Nhân viên cần tra trong phạm vi bên cấp mã và khách được giao, sau đó nối tới định danh nội bộ. Phải bảo toàn số 0 đầu và mã gốc nếu chúng có ý nghĩa nhận diện; không tự chuyển thành số rồi nối sang yêu cầu khác.

Bộ đối chiếu tối thiểu gồm:

1. Yêu cầu/nhiệm vụ lấy đang còn hiệu lực và đúng nhân viên hoặc tổ phụ trách.
2. Chủ hàng và đơn vị giữ hàng tại nguồn phù hợp với phạm vi được giao.
3. Kiện hoặc tập kiện nằm trong danh sách được phép lấy ở lần này.
4. Nhãn, mã đối tác và nhãn thay đã được nối về đúng kiện gốc nếu có.
5. Những thay đổi/hủy/nhận trước đó đã được kiểm để không lấy thêm cùng phần hàng.
6. Số lượng thực thấy được kiểm bằng **tập mã kiện**, không bằng tổng số lần quét.

Nhãn đọc được là đầu vào nhận diện, không phải bằng chứng hàng đã được chấp nhận. Nếu mã đọc ra đúng vận đơn nhưng thiếu mã kiện trong vận đơn nhiều kiện, cần phương thức xác định kiện cụ thể theo quy trình. Không đánh dấu một kiện đại diện rồi mặc định nhận đủ cả vận đơn.

### Cùng số kiện vẫn có thể sai hàng

Danh sách dự kiến là `{K-71A, K-71B, K-71C}`. Tại điểm lấy xuất hiện `{K-71A, K-71B, K-99X}`. Cả hai tập có ba phần tử, nhưng không khớp:

- Thực thấy đúng dự kiến: `{K-71A, K-71B}`.
- Dự kiến chưa thấy: `{K-71C}`.
- Ngoài phạm vi hiện tại: `{K-99X}`.

`K-99X` không bù cho `K-71C` chỉ vì cùng kích thước hoặc cùng điểm giao. Cần mở sai lệch nhận diện/nhãn hoặc đề nghị bổ sung phạm vi có căn cứ. Chưa có quyết định mới thì không nhận vào `VD-7101`, không đổi nhãn tại chỗ để “khớp danh sách” và không phát sinh COD cho kiện lạ.

### Nhận từng phần phải được cho phép và có đầu ra phần còn lại

Nếu dịch vụ cho phép nhận tách, việc nhận `K-71A`, `K-71B` cần có:

- Danh sách đúng hai kiện được chấp nhận, tình trạng quan sát và bên nhận giữ sau bàn giao.
- Hồ sơ xác nhận đủ điều kiện đối với hai kiện này.
- `K-71C` còn mở với lý do cụ thể: chưa sẵn sàng, chưa đủ người có quyền giao hoặc chưa xác minh đúng điểm.
- Người chịu trách nhiệm xử lý phần còn lại, hạn phản hồi và nhiệm vụ tiếp theo nếu được chấp thuận.
- Quy tắc tổng hợp vận đơn: **đã nhận 2/3**, không phải đã lấy toàn bộ.

Nếu dịch vụ yêu cầu nhận nguyên bộ, nhân viên không tự chia chỉ vì hai kiện đã đưa ra cửa. Cần giữ quyết định chờ/từ chối theo điều kiện dịch vụ, đồng thời phản ánh đúng thực tế ai còn giữ hàng. Lập kế hoạch nhận tách và thực sự nhận tách là hai mốc khác nhau.

## 4. Đúng địa điểm phải xuống đến điểm bàn giao thực hiện được

Địa chỉ pháp nhân, địa chỉ thanh toán và điểm lấy có thể không giống nhau. Trong một khu kho, cùng địa chỉ đường còn có nhiều cổng, cửa xuất và đơn vị thuê. Do đó cần mô tả hai lớp:

| Lớp | Ví dụ dữ liệu | Ý nghĩa |
|---|---|---|
| Cơ sở | `WH-71`, địa chỉ khu kho, bản đồ tiếp cận | Xác định khu vực lớn và đơn vị quản lý |
| Điểm bàn giao | `WH-71/G2`, cửa xuất số 2, quầy hàng CH-A | Xác định nơi diễn ra việc đối chiếu và chuyển giữ |
| Hướng dẫn tiếp cận | Xe được vào, người mở cổng, khung có nhân sự, vị trí dừng | Xác định có thực hiện được công việc đã chấp thuận |
| Quan sát tại chỗ | Cổng đang đứng, biển chỉ dẫn, đầu mối đã gặp, thời điểm | Ghi thực tế để so với cấu hình, không sửa cấu hình theo quan sát |

GS1 có hệ thống định danh bên tham gia và địa điểm bằng GLN. Khi một mạng dùng GLN hoặc mã địa điểm nội bộ, mã phải gắn với dữ liệu nền được quản lý. Bài học không yêu cầu mọi cửa kho bắt buộc có GLN và không coi một mã địa điểm là bằng chứng người trước mặt có quyền giao hàng.

### Tọa độ giúp tiếp cận, không tự nghiệm thu

Vị trí thiết bị có thể gần đúng khu kho nhưng ở cổng giao của bên khác. Tín hiệu không ổn định, nhiều tầng, khuôn viên rộng hoặc điểm ghim cũ đều có thể tạo chênh lệch. Quy tắc sử dụng GPS cần tách:

- Hỗ trợ tìm đường và phát hiện lệch vị trí cần kiểm tra.
- Xác nhận điểm bàn giao bằng thông tin cơ sở/cổng và người có quyền.
- Chứng minh nhận giữ bằng hồ sơ đúng phạm vi kiện cùng sự chấp nhận của hai bên.

Không tự đổi địa chỉ lấy sang tọa độ vừa ghi để làm việc kiểm tra đạt. Cũng không chỉ vì GPS lệch một khoảng mà kết luận gian lận. Ghi mức tin cậy, dữ kiện còn thiếu và đường xử lý; nếu người vận hành chấp nhận ngoại lệ thì phải lưu căn cứ, phạm vi và người duyệt.

### Đổi cổng khác đổi cơ sở, nhưng đều cần kiểm phạm vi

Chuyển từ cửa G2 sang G3 trong cùng kho có thể đơn giản hơn đổi sang một kho khác, nhưng vẫn tác động đến nhân sự, người có quyền và danh sách hàng. Nếu chỉ dẫn mới được chấp thuận cho `K-71C`, không được sửa hồi tố điểm nhận `K-71A`, `K-71B` thành G3.

Một đề nghị đổi địa điểm phải cho biết ai đề nghị, kiện nào bị ảnh hưởng, điểm cũ/mới, phiên bản có hiệu lực và kết quả xác nhận của người thực hiện. Nếu nhân viên đã nhận giữ một phần hàng, thay đổi chỉ dẫn tương lai không đưa những kiện đó trở lại chủ hàng. Nếu đề nghị chuyển cho nhân viên khác, phải chốt phần việc còn lại và xác nhận dừng/nhận của người cũ trước khi phát việc có thể gây lấy trùng.

## 5. Luồng xác nhận và bảng quyết định tại hiện trường

```mermaid
flowchart TD
    A["Mở nhiệm vụ lấy và phiên bản có hiệu lực"] --> B["Đối chiếu cơ sở và điểm bàn giao thực tế"]
    B --> C["Xác minh người giao và phạm vi quyền"]
    C --> D["Đối chiếu chủ hàng, yêu cầu và tập mã kiện"]
    D --> E{"Ba trục đủ căn cứ?"}
    E -->|Chưa| F["Ghi sai lệch, giữ rõ bên giữ và giao người xử lý"]
    F --> G["Nhận quyết định có thẩm quyền và phạm vi"]
    G --> B
    E -->|Đủ| H["Kiểm điều kiện nhận và tình trạng trong phạm vi"]
    H --> I{"Cho phép nhận phần hiện có?"}
    I -->|Không| F
    I -->|Có| J["Xác nhận bàn giao đúng từng kiện"]
    J --> K["Lưu bằng chứng, thời điểm và nhận giữ"]
    K --> L["Mở phần còn lại, đồng bộ và chống tính trùng"]
```

Sơ đồ không có nhánh “bỏ qua vì khách quen”. Tại mỗi điểm dừng cần ghi được **việc nào bị chặn**, không gom toàn bộ tình huống thành một nhãn lỗi không có chủ thể.

| Tình huống | Quyết định được phép trong dịch vụ giả định | Điều không được tự làm |
|---|---|---|
| Ba trục khớp, điều kiện nhận đủ | Nhận đúng tập kiện và tạo hồ sơ bàn giao | Ghi đã giao cho người nhận cuối |
| Đúng người, đúng điểm, chỉ hai trong ba kiện khớp; được nhận tách | Nhận hai kiện đã kiểm; phần còn lại có hồ sơ/nhiệm vụ riêng | Ký đủ ba hoặc lấy kiện khác thay |
| Người giao chưa có căn cứ quyền | Chờ đầu mối có thẩm quyền xác minh trước nhận bình thường | Coi biết mã đơn là đủ quyền |
| Người chỉ có quyền giao A/B lại đưa C | Chỉ xét A/B trong quyền hiện tại; C chờ xác minh bổ sung | Mở rộng ủy quyền dựa trên sự hiện diện của C |
| Đúng người và hàng, điểm thực tế khác chỉ dẫn | Kiểm loại thay đổi, điều kiện tiếp cận và chấp thuận | Sửa đè địa chỉ rồi đóng đã lấy |
| Nhãn thuộc khách khác hoặc không phân giải duy nhất | Giữ riêng kiện, mở đối chiếu mã với bên có quyền | Chọn hồ sơ gần giống nhất |
| Yêu cầu bị hủy nhưng có bằng chứng đã nhận trước thời điểm hủy | Ghi thực tế nhận, xét hiệu lực hủy và xử lý phần đang giữ | Xóa bàn giao để báo chưa lấy |
| Mất mạng, dữ kiện đủ trong phạm vi ngoại tuyến đã được duyệt | Làm đúng phần được phép, lưu nguồn/phiên bản và bằng chứng tại chỗ | Tự chấp nhận người/điểm/mã mới ngoài phạm vi |
| Không đủ căn cứ làm ngoại tuyến | Giữ công việc chờ xác minh, liên hệ theo quy trình hoặc hẹn lại | Đánh dấu đã lấy để về kho giải thích sau |
| Đã nhận nhưng biên bản mâu thuẫn | Ghi sự việc và bên đang giữ, mở xác minh/bảo lưu | Phủ nhận hàng đang trên xe vì hồ sơ chưa hoàn chỉnh |

Quyết định nhận còn có các cổng điều kiện khác như quy cách, chứng từ và năng lực đã chốt. Ba trục danh tính ở bài này là **cần**, không thay thế mọi điều kiện nhận gửi. Với hàng chưa rõ hoặc dấu hiệu không an toàn, chuyển người có chuyên môn theo quy trình; không tự mở, thử hoặc đưa vào luồng thường chỉ để hoàn thành định mức.

## 6. Bằng chứng cần nối được người, hàng, nơi và hiệu lực

Một ảnh hoặc chữ ký đứng riêng thường không trả lời đủ câu hỏi nghiệp vụ. Hồ sơ bàn giao nên liên kết các trường sau trong phạm vi cần thiết:

| Nhóm | Căn cứ phải nối được | Ví dụ |
|---|---|---|
| Công việc | Nhiệm vụ, người/tổ được phân công và phiên bản chỉ dẫn | `YL-71-1/v1`, nhân viên R |
| Nguồn | Chủ hàng và đơn vị giữ trước bàn giao | `CH-A`, `WH-71` |
| Người giao | Người thực giao, vai trò, tham chiếu quyền và kết quả kiểm | H, `UQ-71-H`, chỉ A/B |
| Hàng | Danh sách kiện thực nhận và mối liên kết đang dùng | A/B thuộc `VD-7101` |
| Địa điểm | Điểm dự kiến, điểm thực tế và giải thích ngoại lệ nếu có | `WH-71/G2` |
| Thời gian | Thời điểm sự việc, thời điểm gửi/nhận dữ liệu, thời điểm được xác minh | 09:50 / 10:08 / 10:09 |
| Điều kiện | Mức kiểm, tình trạng quan sát, thiếu/thừa, phạm vi chấp nhận | Nhận hai kiện kín; không kiểm từng món |
| Kết quả | Bên giữ sau mốc, phần còn lại, công việc phải làm tiếp | R giữ A/B; C chờ người có quyền |
| Tiền | Yêu cầu thu theo phạm vi, không ghi thực thu khi chưa thu | COD kế hoạch A/B 650.000 đồng |

Chữ ký của H tại 09:50 xác nhận đúng nội dung trên biên bản, không tạo quyền cho các kiện không được liệt kê. Nếu dùng ảnh, phải mô tả ảnh dùng để chứng minh mã kiện/tình trạng/cửa bàn giao nào; ảnh xe đứng ngoài cổng không chứng minh hàng đã ở trong xe.

Với sai lệch cần giữ cả thông tin dự kiến và quan sát. Nếu địa điểm cấu hình sai nhưng bên có quyền đã chấp thuận địa điểm thực, lưu một quyết định điều chỉnh có tham chiếu, không sửa dòng dự kiến cũ để lịch sử trông như chưa từng có lệch.

### Các mốc thời gian không thể hoán đổi

Sự việc nhận A/B xảy ra 09:50; do mất mạng đến 10:08 máy chủ mới nhận, 10:09 mới hoàn tất đối chiếu. Báo cáo phải nêu cách nhìn:

- **Theo điều hệ thống biết lúc 10:00:** chưa có dữ liệu đủ để chốt đã nhận A/B trong bản tổng hợp trung tâm; nhiệm vụ ngoài hiện trường có thể đang làm.
- **Hồi cứu sau xác minh lúc 10:09:** có căn cứ chấp nhận việc nhận A/B thực sự xảy ra 09:50.

Không chuyển giờ sự việc sang 10:09 để vừa khớp log máy chủ, cũng không viết lại ảnh chụp báo cáo 10:00 thành một báo cáo vốn đã biết A/B. Cần lưu căn cứ để giải thích thay đổi kết luận và mốc dữ liệu sử dụng.

## 7. Ví dụ hoàn chỉnh: kho dùng chung, quyền hạn theo kiện và đổi cửa xuất

### 7.1. Dữ kiện và chính sách đã được chấp thuận

Cửa hàng `CH-A` thuê `WH-71` giữ hàng. Khu kho cùng địa chỉ có ba cửa: G1 phục vụ khách khác; G2 và G3 đều thuộc phần hàng của CH-A nhưng có người phụ trách riêng. Địa chỉ hợp đồng của CH-A không phải điểm lấy.

Đơn `DH-7101`, vận đơn `VD-7101` có ba kiện. Mọi giá trị dưới đây là đồng Việt Nam; phí vận chuyển do người gửi trả riêng, không trừ vào COD.

| Kiện | Nội dung minh họa | COD được phân bổ | Trạng thái ban đầu |
|---|---|---:|---|
| `K-71A` | Nhóm hàng A | 400.000 | Sẵn sàng tại G2 |
| `K-71B` | Nhóm hàng B | 250.000 | Sẵn sàng tại G2 |
| `K-71C` | Nhóm hàng C | 350.000 | Chờ xuất ở G2, chưa có người giao phù hợp |
| Tổng | Ba kiện nguyên vẹn | **1.000.000** | Chưa được hãng nhận giữ |

Chính sách của tình huống:

1. Được nhận tách theo từng kiện; ghi riêng nhiệm vụ tiếp tục cho phần chưa nhận.
2. H có hồ sơ `UQ-71-H` do quản lý có thẩm quyền của CH-A xác nhận, cho bàn giao **A/B tại G2**, hiệu lực 09:00–10:15 ngày D. H không có quyền đổi COD hay giao C.
3. Người trực cổng G1 chỉ giúp tiếp cận; không có quyền xuất hàng CH-A.
4. Nhân viên R được giao nhiệm vụ `YL-71-1/v1` lấy ba kiện dự kiến tại G2. Một nhiệm vụ có thể kết thúc nhận một phần nếu phần còn lại được chuyển sang đầu việc rõ ràng.
5. Ngoại tuyến chỉ được nhận phần đã có căn cứ quyền, định danh và điểm lấy trong bản được xác nhận trước mất mạng; tại thời điểm thực hiện bản đó không quá 15 phút và không có thông tin thu hồi mà nhân viên đã biết. Không tiếp nhận thay đổi người/điểm/kiện mới chỉ bằng lời nói trong lúc không kiểm được căn cứ.
6. Chính sách ngoại tuyến là giả định, không khẳng định bộ nhớ thiết bị luôn mới. Mạng áp dụng cách khác phải định nghĩa lại cổng này; nếu rủi ro/căn cứ không đáp ứng thì chờ xác minh, không tự nhận.
7. Mỗi sự kiện giữ nguyên định danh khi gửi lại; việc nhận giữ chỉ ghi một lần cho cùng sự việc đã được chấp nhận.

### 7.2. Nhật ký kiểm tra, bàn giao và điều chỉnh

| Thời điểm phát sinh | Sự việc và căn cứ | Kết quả được phép ghi |
|---|---|---|
| 09:40 D | R đến G1 do điểm ghim dẫn tới lối vào gần nhất; biển cửa ghi đơn vị khác. Người trực cổng biết tên CH-A nhưng không có quyền bàn giao | Chưa xác nhận đúng điểm; chưa nhận kiện nào; liên hệ đầu mối đã đăng ký để tìm G2 |
| 09:44 D | R tới G2, kiểm nhiệm vụ v1 và căn cứ `UQ-71-H` qua kênh đã được chấp nhận; nhận diện H, A/B và phạm vi G2 | Ba trục khớp cho A/B; C chưa đủ căn cứ quyền bàn giao |
| 09:48 D | Thiết bị tạm mất kết nối. R vẫn có bản căn cứ được xác nhận 09:44 | Không có quyền tự mở rộng phạm vi; chỉ tiếp tục phần đáp ứng chính sách ngoại tuyến |
| 09:50 D | H bàn giao A/B; R kiểm nhận hai mã riêng và cùng H xác nhận `BG-LAY-71-1`. Sự kiện `PK-71-1` ghi A/B tại G2 | R thực sự nhận giữ A/B; bằng chứng là hai kiện, không phải đủ ba |
| 09:52 D | H đưa C ra và nói có thể ký luôn, nhưng quyền của H không bao gồm C. C vẫn ở khu kho, R không nhận | C chờ người có quyền; không cộng thêm kiện và không ký đủ vận đơn |
| 10:00 D | Quản lý có thẩm quyền xác nhận N được giao C tại G3; yêu cầu chỉ dẫn v2 dành riêng C. Trung tâm đang chờ R biết và chấp nhận thực hiện | Có thay đổi được duyệt, chưa kết luận R đã tới G3 hoặc đã nhận C; không sửa điểm nhận A/B |
| 10:08 D | R kết nối lại, gửi `PK-71-1`; trung tâm nhận bản tin. R nhận chỉ dẫn cho phần C, xác nhận nhiệm vụ `YL-71-2/v2` tại G3 và quyền của N | Khôi phục theo bằng chứng; chỉ dẫn C có hiệu lực thực hiện với R từ lúc xác nhận, không từ giờ giả định R đã biết |
| 10:09 D | Đối chiếu `PK-71-1` với `BG-LAY-71-1` và quyền H tại 09:50 đạt | Chấp nhận kết quả thực nhận A/B lúc 09:50; trung tâm hiển thị 2/3 kiện đã nhận |
| 10:12 D | Tại G3, N bàn giao đúng C trong quyền đã xác nhận; `BG-LAY-71-2`, sự kiện `PK-71-2` đạt | R nhận C lúc 10:12; cộng thành 3/3 kiện đã nhận, có hai điểm bàn giao thực tế theo phạm vi |
| 10:16 D | Thiết bị gửi lại nguyên `PK-71-1` do chưa thấy phản hồi trước đó | Ghi dấu vết gửi lại; không tăng thành năm kiện, không mở nhiệm vụ lấy mới |
| 10:18 D | Bản ghi phân công v1 phát sinh 09:44 mới tới một hệ thống phụ | Bổ sung lịch sử v1; không kéo C trở về chờ G2 hoặc xóa nhận tại G3 |
| 11:05 D | Kho hãng nhận đủ A/B/C theo danh sách `BG-KHO-71`, R và bên nhận đối chiếu đủ mã | Chuyển nhận giữ đúng ba kiện từ R sang kho hãng; khác mốc nhận từ nguồn |

Ở 09:50, căn cứ xác nhận trước mất mạng mới sáu phút và còn hiệu lực cho A/B. C không thuộc căn cứ đó, nên không có lý do nhận C ngoại tuyến. Chính sách này không nói rằng việc thu hồi quyền không bao giờ xảy ra trong lúc mất mạng; nó xác định **phạm vi rủi ro và điều kiện chấp nhận** cho dịch vụ giả định. Nếu sau đó phát hiện căn cứ thực sự đã bị thu hồi trước 09:50, phải xét lại với lịch sử và hàng đang giữ, không xóa dấu vết nhận.

### 7.3. Sản phẩm đầu ra: bảng xác nhận theo từng kiện

| Kiện | Người giao có quyền | Điểm thực nhận | Mốc nhận từ nguồn | Hồ sơ | Bên giữ sau 11:05 |
|---|---|---|---|---|---|
| A | H, phạm vi `UQ-71-H` | G2 | 09:50 D | `BG-LAY-71-1`, `PK-71-1` | Kho hãng theo `BG-KHO-71` |
| B | H, phạm vi `UQ-71-H` | G2 | 09:50 D | `BG-LAY-71-1`, `PK-71-1` | Kho hãng theo `BG-KHO-71` |
| C | N, căn cứ mới được xác nhận | G3 | 10:12 D | `BG-LAY-71-2`, `PK-71-2` | Kho hãng theo `BG-KHO-71` |

Đầu ra nhiệm vụ:

- `YL-71-1`: đến đúng G2 sau xử lý sai cổng; nhận A/B; đóng phần thực hiện đó và dẫn sang `YL-71-2` cho C. Không ghi “thất bại toàn bộ” vì đã có nhận thực tế.
- `YL-71-2`: chỉ C; hoàn tất sau `BG-LAY-71-2`. Không lấy lại A/B và không sinh đơn/kiện thay thế.
- `VD-7101`: nhận tách 2/3 tại mốc 10:09 trung tâm, nhận đủ 3/3 sau xác nhận C. Đây là kết quả nhận gửi, chưa phải kết quả giao cuối.
- Sai cổng G1 là một ghi nhận tiếp cận, không phải một lần bàn giao từ chủ hàng và không tạo phần hàng đã nhận.

### 7.4. Theo dõi tiếp đến POD và tiền thu hộ

Ở ngày D+1, lần giao `LG-71-1` bàn giao thành công A/B với POD đúng hai kiện và thu 650.000. C chưa giao do người nhận vắng; lần giao tiếp `LG-71-2` ở D+2 giao C, có POD và thu 350.000. Không có hoàn hàng hoặc phí trừ vào COD trong nhánh chính này.

| Phạm vi | Giao được xác nhận | COD thực thu | Tiền quỹ đã nhận | Chênh chưa xử lý |
|---|---|---:|---:|---:|
| A/B, D+1 | Hai kiện, POD gắn `LG-71-1` | 650.000 | 640.000 | 10.000 |
| C, D+2 | Một kiện, POD gắn `LG-71-2` | 350.000 | 350.000 | 0 |
| Cả vận đơn | Ba kiện có bằng chứng riêng | **1.000.000** | **990.000** | **10.000** |

Tiền của D+1 chưa nộp đủ không làm quyền nhận tại G2 mất hiệu lực, không đổi điểm nhận C và không được sửa số thực thu còn 640.000 để cân bảng kê. Gắn chênh lệch 10.000 với bên có trách nhiệm nộp trong đợt D+1; việc chuyển trả cho chủ hàng là mốc khác, chưa có dữ kiện trong tình huống để xác nhận đã thực hiện.

Đường nối truy vết cần đi được theo cả hai chiều: từ POD hoặc khoản thu tìm về kiện và hồ sơ nhận nguồn; từ hồ sơ nhận nguồn tìm tới kết quả giao/hoàn và tiền liên quan. Nhưng sự có mặt của liên kết không đồng nghĩa mọi nghĩa vụ đã hoàn tất.

### 7.5. Vì sao chọn cách mô tả này?

1. **Quyền có phạm vi theo kiện:** giải thích được vì sao H giao A/B hợp lệ nhưng C chưa được nhận; không phải chờ toàn bộ vận đơn vì một kiện thiếu căn cứ nếu nhận tách được phép.
2. **Địa điểm có lịch sử:** giữ được A/B nhận G2, C nhận G3, thay vì ghi một địa chỉ cuối cùng cho mọi dòng và mất bằng chứng cũ.
3. **Sự việc khác dữ liệu đến:** lưu 09:50 là mốc thực nhận A/B, 10:08 là mốc trung tâm biết dữ liệu, 10:09 là mốc chấp nhận kết luận.
4. **Tách công việc khỏi đối tượng hàng:** hai nhiệm vụ lấy xử lý một tập ba kiện, không tạo thêm đơn hoặc COD khi điều phối tiếp.
5. **Tiền có chuỗi độc lập:** phân biệt COD kế hoạch, đã thu, quỹ nhận và chuyển chủ hàng, để sai lệch không bị che bằng sửa trạng thái hàng.

Một nhánh biên độc lập: nếu N chỉ được xác nhận qua một cuộc gọi đến từ số chưa đăng ký và không có đường đối chiếu có thẩm quyền, C chưa đủ điều kiện nhận bình thường tại 10:12. C vẫn do WH-71 giữ, nhiệm vụ chờ xác minh có chủ xử lý; bảng 3/3 và COD 1.000.000 của nhánh chính không được áp dụng cho nhánh này. Không cộng thêm một lần nhận giả định vào nhật ký chính.

## 8. Quy tắc và tiêu chí nghiệm thu có thể quan sát

Các tiêu chí sau là sản phẩm yêu cầu nghiệp vụ cho dịch vụ giả định, không phải phép kiểm phần mềm đã được chạy:

| Mã | Đầu vào/sự kiện | Kết quả đạt | Kết quả phải bị chặn |
|---|---|---|---|
| AC-01 | Người giao đúng danh tính nhưng quyền chỉ A/B | Chỉ mở kết quả bàn giao hợp lệ cho A/B | Tự mở C do cùng vận đơn |
| AC-02 | Đến G1 trong cùng khu kho, nhiệm vụ ghi G2 | Ghi lệch tiếp cận và đường xác minh | Đóng đúng điểm chỉ vì GPS gần |
| AC-03 | Hai mã đúng và một mã thuộc khách khác | Hiện thiếu/thừa theo tập mã, không chỉ tổng đếm | Dùng ba lượt quét để nhận đủ ba dự kiến |
| AC-04 | Nhận tách được cho phép, C chưa đủ căn cứ | Ghi A/B thực nhận, C còn mở với owner và bước tiếp | Ghi nhận đủ hoặc đánh hủy cả đơn |
| AC-05 | N đề nghị giảm COD nhưng không có quyền sửa | Giữ số được duyệt, mở đề nghị riêng | Đổi tiền chỉ vì N là người giao C |
| AC-06 | Đổi G3 chỉ áp dụng C, A/B đã nhận G2 | Lưu hai phạm vi địa điểm và phiên bản | Sửa điểm lịch sử A/B thành G3 |
| AC-07 | Căn cứ ngoài phạm vi ngoại tuyến | Chờ xác minh trước nhận bình thường | Tạo quyền tạm không có căn cứ |
| AC-08 | Gửi lại `PK-71-1` giống nội dung | Một kết quả A/B và dấu vết các lượt gửi | Tạo thêm hai kiện hoặc nhiệm vụ lấy |
| AC-09 | Cùng mã sự kiện nhưng nội dung kiện khác | Hồ sơ xung đột cần xác minh, chưa áp thay đổi | Coi là trùng bình thường rồi bỏ chênh lệch |
| AC-10 | Phân công v1 tới sau nhận C theo v2 | Lưu lịch sử, giữ nhận C có căn cứ | Hạ trạng thái theo thứ tự bản tin tới |
| AC-11 | Có nhận thực tế, hồ sơ ký sau còn mâu thuẫn | Giữ rõ bên đang cầm hàng và hồ sơ xác minh | Xóa dấu vết để báo chưa nhận |
| AC-12 | POD A/B hợp lệ, bảng kê thiếu nộp 10.000 | Giữ giao thành công và mở chênh tiền đúng đợt | Đảo kết quả giao hoặc giảm thực thu để khớp |

Khi nghiệm thu nghiệp vụ cần chỉ rõ sẽ xem bằng chứng nào: tập mã nhận, phiên bản chỉ dẫn, hồ sơ quyền, biên bản/ảnh đúng phạm vi, nguồn sự kiện và bảng kê. Một yêu cầu “xác nhận an toàn” không có tiêu chí quan sát sẽ không giúp xử lý tranh chấp ai đã nhận kiện nào.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa trong yêu cầu |
|---|---|---|
| Coi số liên hệ là người có toàn quyền | Người mở cổng có thể sửa chỉ dẫn hoặc ký nhận vượt phạm vi | Tách liên hệ tiếp cận, người bàn giao và người duyệt; kiểm quyền theo phần việc |
| Đúng địa chỉ đường là đúng điểm lấy | Nhận ở cửa của khách khác trong cùng khu kho | Có mã cơ sở/cổng và đối chiếu thực tế; giữ lệch vị trí thay vì sửa đè |
| Quét vận đơn rồi xác nhận đủ mọi kiện | Che phần chưa được đưa ra hoặc chưa có người giao đúng quyền | Xác nhận theo tập mã kiện, ghi nhận tách và phần còn lại |
| Thấy nhãn giống thì thay kiện thiếu | Tăng sai nghĩa vụ giao/COD, nhận hàng của khách khác | Kiểm bên cấp mã, chủ hàng, nhãn hiệu lực và liên kết kiện gốc |
| Người ký nhận hàng được sửa luôn COD | Thu sai tiền ở chặng cuối hoặc xóa nghĩa vụ cũ | Ma trận quyền riêng cho bàn giao, sửa chỉ dẫn và thay đổi tiền |
| Đồng bộ sau thì lấy giờ máy chủ làm giờ nhận | Bằng chứng quyền tại thời điểm thật bị xét sai; báo cáo lịch sử khó giải thích | Lưu các mốc sự việc/tiếp nhận/chấp nhận và công bố góc nhìn |
| Bản tin đến cuối cùng thắng mọi kết luận | Chỉ dẫn cũ kéo kiện đã nhận trở lại chờ lấy | Xét phạm vi, phiên bản, hiệu lực và quan hệ sự kiện, không chỉ thứ tự tới |
| Thiếu tiền nộp thì sửa số khách đã trả | Mất dấu người giữ tiền và làm bảng kê trông cân giả | Bảo toàn khoản thu có bằng chứng, mở chênh theo đợt và người phải xử lý |

Các quy tắc định danh hay ảnh chụp không làm biến mất nhu cầu phán đoán tại hiện trường. Thiết kế tốt cung cấp một nhánh dừng đủ rõ: ai giữ hàng trong lúc chờ, ai có quyền kết luận, cần thêm căn cứ gì và khi nào phải chuyển cấp.

## Bài thực hành

Bốn tình huống dưới đây độc lập với ví dụ chính và độc lập với nhau. Mỗi bài dùng chính sách đã nêu trong đề; không cộng kiện hoặc tiền của chúng vào vận đơn `VD-7101`.

### Bài 1 — Người quen tại đúng kho nhưng quyền chưa đủ

Yêu cầu `YL-81` cho A/B/C tại cửa Q2 của kho WH-81, được phép nhận tách. M được đăng ký chỉ liên hệ mở cổng. P có quyền giao A/B, hiệu lực 13:00–14:00. Nhân viên đến 13:20, M mở cổng và đưa ba kiện; P hiện diện, xác nhận sẽ giao A/B. C do Q phụ trách, Q chưa đến và chưa có hồ sơ ủy quyền mới. Không có dấu hiệu hàng nguy hiểm, số kiện/nhãn đều khớp danh sách dự kiến.

Yêu cầu: lập bảng quyết định cho A, B, C; xác định ai được ghi là người giao từng kiện, phạm vi biên bản và bên giữ sau mốc. Nêu ít nhất hai dữ kiện cần có để tiếp tục nhận C và một kết quả tổng không được ghi.


### Bài 2 — Cùng số lượng nhưng sai một mã và đổi điểm lấy

Danh sách nhiệm vụ `YL-82/v1` là `{K-82A, K-82B}` tại G4. Tại 08:50, người có quyền giao đủ phạm vi tại G4 đưa `{K-82A, K-83Z}`; `K-83Z` được phân giải về chủ hàng khác. Cũng lúc này có tin nhắn từ đầu mối đã xác thực đề nghị lấy `K-82B` tại G5. Việc đổi điểm cần người điều phối duyệt và nhân viên xác nhận tiếp nhận; hiện cả hai mốc chưa xảy ra. Dịch vụ cho phép nhận tách. Nhân viên chưa cầm giữ kiện nào.

Yêu cầu: phân loại thiếu/thừa, nêu kết quả có thể thực hiện ngay và điều kiện thực hiện tại G5. Lập hai dòng nhật ký dự kiến/quan sát cho phần địa điểm; giải thích vì sao tổng hai kiện không đủ để ký nhận hai.


### Bài 3 — Bàn giao ngoại tuyến và báo cáo theo mốc biết dữ liệu

Dịch vụ cho phép nhận ngoại tuyến trong đúng phạm vi bản đã được xác nhận không quá 10 phút, không có thông tin thu hồi đã biết. Nhân viên xác nhận nhiệm vụ và quyền giao `K-84A` tại G6 lúc 15:00, mất mạng 15:03 và nhận thực tế lúc 15:06, có biên bản. Máy chủ nhận dữ liệu lúc 15:20, hoàn tất xác minh 15:22. Thiết bị gửi lại cùng sự kiện lúc 15:24. Bản phân công cũ “chờ lấy G6” phát sinh 15:00 tới hệ thống phụ lúc 15:25. Ngày sau, A được giao có POD hợp lệ, khách trả 480.000; quỹ nhận 470.000, không có phí được phép khấu trừ.

Yêu cầu: lập kết quả trung tâm tại 15:10 và hồi cứu sau 15:22; chỉ rõ mốc nhận giữ thực tế, xử lý hai bản tin muộn/gửi lại và bảng tiền. Nêu nhánh xử lý nếu phát hiện biên bản không đúng mã kiện, thay vì tự áp dụng kết quả thuận lợi.


### Bài 4 — Thu hồi quyền cho phần chưa nhận và bản tin mâu thuẫn

Nhiệm vụ `YL-85/v1` cho `K-85A`, `K-85B` tại G7 cho phép nhận tách. P có quyền giao hai kiện tại G7 từ 16:00 đến 17:00; R xác minh căn cứ lúc 16:00. Chính sách chỉ cho nhận ngoại tuyến trong 10 phút kể từ mốc xác minh, kể cả đúng biên 16:10, không có thông tin thu hồi đã biết và không thay người/điểm mới. R mất mạng 16:03; nhận A từ P tại G7 lúc 16:05, có biên bản `BG-85A` và sự kiện `EV-85A` gắn đúng A.

Lúc 16:06, bên có thẩm quyền thu hồi quyền của P **chỉ đối với B**, đồng thời phê duyệt Q giao B tại G8. B vẫn nằm tại kho, chưa được R nhận. R kết nối lại lúc 16:12; trung tâm đối chiếu và chấp nhận bằng chứng A, còn R mới biết quyết định 16:06. Lúc 16:18, R xác minh quyền Q và chấp nhận chỉ dẫn `YL-85/v2` chỉ B tại G8; 16:22 thực nhận B, có `BG-85B` và sự kiện riêng `EV-85B` được xác minh. Lúc 16:25, một bản tin tới với **cùng mã `EV-85A` nhưng nội dung đổi thành B tại G7 lúc 16:09**; chưa có căn cứ chấp nhận nội dung đổi này. Các quy tắc trên là dữ liệu giả định, không phải chuẩn chung.

Yêu cầu: lập bảng tại 16:12, 16:23 và 16:26 với phạm vi đã nhận, người/điểm bàn giao, bên giữ và việc còn mở. Giải thích mốc 16:06 không sửa được lịch sử A; xác định cách xử lý bản tin 16:25 và người phải xác minh. Viết hai tiêu chí nghiệm thu ngăn nhận trùng hoặc đổi sai địa điểm lịch sử.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Người giao và phạm vi biên bản:**

| Kiện | Quyết định trong lần đến 13:20 | Người thực giao ghi trên hồ sơ | Bên giữ sau khi thực hiện đúng quyết định |
|---|---|---|---|
| A | Có thể nhận sau kiểm đủ điều kiện và xác nhận bàn giao | P, trong quyền 13:00–14:00 | Nhân viên lấy nếu đã nhận thực tế |
| B | Như A, biên bản liệt kê riêng B | P, không ghi thay thành M | Nhân viên lấy nếu đã nhận thực tế |
| C | Chờ người có quyền, chưa ký nhận | Chưa có người giao hợp lệ được xác minh | Kho WH-81 |

A/B có thể được nhận từ P sau kiểm đủ điều kiện và xác nhận thực tế; M không trở thành người có quyền chỉ vì mở cổng. C còn do kho giữ, có đầu mối xác minh quyền/người giao và bước hẹn tiếp. Cần căn cứ quyền của Q hoặc người thay được chấp thuận và điều kiện địa điểm/thời gian còn phù hợp. Không ký đã nhận 3/3, không đổi tên người giao A/B thành M vì M là số liên hệ. Phần còn lại phải giao đầu mối có thẩm quyền của kho/chủ hàng xác minh người được giao C và phạm vi, hiệu lực, điểm bàn giao; sau đó điều phối chốt thời gian thực hiện. Bảng là quyết định cho phép, không tự chứng minh A/B đã nhận nếu chưa có bàn giao. Biên bản chỉ gồm A/B thực sự được nhận, kèm mốc và người nhận.

2. **Bài 2 — Đúng tập mã và hiệu lực điểm lấy:**

| Phần hàng | Phân loại tại 08:50 | Quyết định |
|---|---|---|
| K-82A | Thuộc dự kiến và đang hiện diện ở G4 | Được xét nhận tách sau kiểm đủ điều kiện, lập hồ sơ đúng A |
| K-82B | Dự kiến nhưng chưa có ở G4 | Giữ phần còn mở, xác minh đề nghị G5 và người được giao B |
| K-83Z | Ngoài yêu cầu/chủ hàng | Không nhận vào YL-82, không thay nhãn để bù B |

| Dòng nhật ký | Dự kiến/chỉ dẫn | Quan sát hoặc đề nghị được ghi |
|---|---|---|
| G4/v1, 08:50 | A/B tại G4 | Thực thấy A và Z; A đúng phạm vi, B thiếu, Z ngoài phạm vi; chưa nhận giữ |
| Đề nghị G5, 08:50 | V1 vẫn là căn cứ hiện tại; đề nghị chỉ B | G5 là điểm được đề nghị, chưa được duyệt hoặc nhân viên xác nhận; chưa có nhận B tại G5 |

`K-82A` là giao đúng phạm vi tại G4 nếu kiểm nhận đạt; `K-82B` thiếu ở điểm hiện tại, `K-83Z` ngoài phạm vi. Không đổi nhãn Z hoặc đưa vào vận đơn của 82. Tin nhắn đổi điểm là đề nghị đã có nguồn, chưa phải chỉ dẫn có hiệu lực thực hiện. Nhật ký giữ G4/v1 cùng quan sát thực tế; G5 trở thành điểm thực hiện cho B sau đúng hai mốc chấp thuận/tiếp nhận và kiểm người giao tại đó. Số phần tử bằng nhau không chứng minh hai tập mã bằng nhau. Sau khi điều phối duyệt và nhân viên tiếp nhận chỉ dẫn riêng B, vẫn cần đối chiếu quyền người giao, mã B và điểm G5 thực tế trước bàn giao. Không sửa dòng lịch sử A ở G4 thành G5.

3. **Bài 3 — Thời điểm thực nhận và thời điểm biết dữ liệu:**

| Góc nhìn | Kết luận có căn cứ | Phần không được suy ra |
|---|---|---|
| Trung tâm tại 15:10 | Chưa có dữ liệu đủ chốt đã lấy; nhiệm vụ ngoài hiện trường cần theo dõi | Không tự kết luận chưa từng nhận hoặc tạo lượt lấy thay thế |
| Hồi cứu sau 15:22 | A được thực nhận 15:06 từ người/điểm đã xác minh 15:00; có biên bản đã đối chiếu | Không sửa giờ nhận thành 15:20 hoặc 15:22 |
| Bản gửi lại 15:24 và phân công cũ 15:25 | Một kết quả nhận A; giữ dấu vết gửi lại và lịch sử phân công | Không nhận lần hai hoặc hạ A về chờ lấy |
| Ngày sau | POD giao A hợp lệ; thực thu 480.000, quỹ nhận 470.000, chênh 10.000 | Chưa biết đã chuyển tiền cho chủ hàng; thiếu nộp không đảo POD |

Tại 15:10 trung tâm chưa đủ dữ liệu để chốt đã lấy; sau xác minh có căn cứ nhận lúc 15:06, trong cửa sổ sáu phút kể từ xác nhận. Gửi lại không tăng số kiện, phân công cũ không đảo nhận giữ đã có căn cứ. Thực thu 480.000, quỹ nhận 470.000, chênh 10.000 cần xử lý riêng; chưa có dữ kiện tiền chuyển cho chủ hàng. Nếu biên bản sai mã, mở xung đột đúng phạm vi, xác định hàng đang do ai giữ và cần chứng cứ gì; không xóa nhận thực tế hoặc mặc định kết quả đã xác minh là đúng chỉ vì có chữ ký. Việc xét lại chứng cứ phải có chủ hồ sơ xác minh, giữ bản gốc và xác định đúng phạm vi ảnh hưởng. Trong lúc chờ, vẫn ghi rõ ai thực tế đang giữ kiện; chữ ký sai mã không đủ để chốt danh tính A.

4. **Bài 4 — Giữ riêng phạm vi thu hồi và nguồn sự kiện xung đột:**

| Mốc dữ liệu | Kết quả nhận được chấp nhận | Người/điểm và bên giữ | Việc còn mở |
|---|---|---|---|
| 16:12 | 1/2: A thực nhận 16:05 | P giao A tại G7, R giữ A; B do kho giữ | B không được nhận từ P; xác minh Q/G8 và tiếp nhận chỉ dẫn mới |
| 16:23 | 2/2: A 16:05 và B 16:22 | A từ P/G7, B từ Q/G8; R giữ hai kiện | Lưu hai biên bản/phiên bản, chờ bàn giao tiếp theo nếu chưa xảy ra |
| 16:26 | Hai kết quả trên còn căn cứ riêng; thêm hồ sơ xung đột EV-85A | Không sửa người/điểm lịch sử; R vẫn thực giữ A/B | Đầu mối quản lý nguồn sự kiện đối chiếu thiết bị, người thao tác và BG-85A/B; người có quyền kết luận ảnh hưởng |

A được nhận trước 16:06, trong phạm vi quyền và cửa sổ ngoại tuyến, còn quyết định thu hồi chỉ nêu B. Do đó nó không phủ định căn cứ A hoặc đổi điểm nhận A sang G8. Đối với B, quyết định duyệt lúc 16:06 chưa chứng minh R đã biết hoặc đã bàn giao tại G8; hai mốc 16:18 và 16:22 phải giữ riêng.

Bản tin 16:25 không phải gửi lại nguyên vẹn vì mã sự kiện trùng nhưng đối tượng/điểm/thời gian đổi. Giữ bản gốc và bản mâu thuẫn, chưa áp nội dung đổi; đối chiếu nguồn với hai biên bản và quyền tương ứng, không đếm B lần hai hay thay kết quả EV-85B chỉ theo thứ tự đến. Nếu sau xác minh phải hiệu chỉnh thì lưu quyết định và tính lại đúng phần bị ảnh hưởng, không xóa hàng thực đang giữ.

Hai tiêu chí nghiệm thu: (a) khi thu hồi chỉ B được tiếp nhận, lịch sử A vẫn P/G7/16:05, B chỉ hoàn tất sau BG-85B; (b) khi cùng EV-85A có nội dung khác, tổng nhận vẫn hai mã kiện phân biệt, hồ sơ xung đột mở với người xử lý và không tự đổi B sang G7. Các tiêu chí quan sát được trên tập mã, biên bản và lịch sử quyết định, không chỉ trên nhãn trạng thái tổng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao người liên hệ mở cổng không mặc nhiên được ký nhận giao mọi kiện trong vận đơn?
2. Khi tọa độ nằm trong khu kho nhưng biển cửa thuộc khách khác, cần xác minh gì trước khi nhận?
3. Đủ số kiện dự kiến nhưng một mã thuộc chủ hàng khác thì vì sao không thể ký nhận đủ?
4. Đề nghị đổi cửa đã được người có thẩm quyền duyệt có đồng nghĩa nhân viên đã nhận chỉ dẫn và đã nhận hàng không?
5. Vì sao phải giữ riêng thời điểm bàn giao, thời điểm máy chủ nhận và thời điểm kết quả được chấp nhận?
6. Nếu chữ ký bàn giao sai phạm vi nhưng kiện thực tế đã nằm trên xe, có thể đưa trạng thái về chưa từng nhận để chờ sửa không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Vai trò liên hệ chỉ hỗ trợ tiếp cận. Quyền bàn giao phải có chủ thể cấp, phần việc, tập kiện và hiệu lực; biết số điện thoại hoặc mã vận đơn không cấp thêm quyền cho C khi quyền chỉ A/B.
2. Đối chiếu cơ sở/cổng, chủ hàng, phiên bản nhiệm vụ và đầu mối có quyền xác minh. GPS giúp tìm đường nhưng không chứng minh đúng cửa hoặc chuyển nhận giữ; ghi lệch và quyết định xử lý thay vì sửa địa chỉ cho khớp.
3. Phải so hai tập định danh, không so hai con số. Một kiện ngoài phạm vi không thay thế được kiện đang thiếu; chỉ nhận phần đã đủ căn cứ nếu được nhận tách, giữ thiếu/thừa và người xử lý riêng.
4. Không. Phê duyệt thay đổi, người thực hiện tiếp nhận chỉ dẫn và bàn giao thực tế là ba mốc. Giữ phạm vi/phát sinh của từng mốc để không báo đã lấy khi hàng vẫn ở kho hoặc viết lại các kiện đã nhận tại cửa cũ.
5. Mốc bàn giao giải thích thực tế và quyền tại lúc đó; mốc tiếp nhận giải thích hệ thống biết gì; mốc chấp nhận giải thích kết luận đã qua đối chiếu. Gộp chúng làm sai báo cáo theo mốc chốt và có thể xét nhầm hiệu lực quyền khi mất mạng.
6. Không phủ nhận nhận giữ thực tế. Lưu bên đang giữ, bằng chứng và điểm mâu thuẫn; giao người xác minh, chặn bước cần căn cứ chưa đủ và hiệu chỉnh có dấu vết khi có quyết định. Sai hồ sơ không tự làm kiện quay về người gửi.

</details>

## Checklist nghiệm thu

- [ ] Xác định riêng bên yêu cầu, chủ hàng, kho nguồn, người liên hệ và người thực giao của mỗi hồ sơ bàn giao.
- [ ] Quyền người thực giao có phần việc, tập kiện, địa điểm và hiệu lực đúng với mốc thực nhận; quyền sửa COD được kiểm riêng.
- [ ] Đối chiếu tập mã kiện phân biệt với đúng chủ hàng/yêu cầu, không thay thế kiện thiếu bằng mã ngoài phạm vi hoặc lượt quét lặp.
- [ ] Ghi được cơ sở, cổng dự kiến, điểm thực nhận và quyết định đổi điểm cho đúng phần hàng, không sửa hồi tố phần đã nhận.
- [ ] Mỗi kết quả nhận có hai bên, mốc thực tế, tình trạng trong phạm vi kiểm và biên bản/nguồn sự kiện nối được với kiện.
- [ ] Khi nhận tách, số đã nhận và chưa nhận khớp tổng phạm vi; phần còn lại có bên giữ, người xử lý và bước tiếp theo rõ ràng.
- [ ] Phần làm ngoại tuyến nằm trong căn cứ và cửa sổ đã duyệt; thay người/điểm ngoài phạm vi phải được xác minh trước nhận bình thường.
- [ ] Gửi lại nguyên sự kiện không cộng nhận; cùng mã khác nội dung mở xung đột và giữ được bản gốc cùng người xử lý.
- [ ] Báo cáo phân biệt lúc xảy ra, lúc hệ thống biết và lúc chấp nhận; bản tin cũ đến muộn không tự hạ kết quả có căn cứ.
- [ ] Liên kết nhận nguồn với POD/lần giao và khoản thu đúng phạm vi; chênh nộp COD không sửa bằng cách giảm thực thu hoặc đảo kết quả hàng.

## Ghi nhớ

Xác nhận tại điểm lấy là chốt **người có quyền + phần hàng đúng + điểm bàn giao đúng + bằng chứng chuyển giữ**. Danh tính, quyền, địa điểm và trạng thái công việc phải có phạm vi cùng hiệu lực; nhãn, số điện thoại, GPS hoặc chữ ký đơn lẻ chỉ trả lời được một phần câu hỏi.

Khi không khớp, cần một quyết định có thể tiếp tục vận hành: phần nào được nhận, phần nào chờ, ai đang giữ, ai phải xử lý và căn cứ nào cần bổ sung. Khi đã có bàn giao, dữ liệu đến muộn hay chỉ dẫn mới không được xóa sự việc cũ; khi đã có POD và tiền thu, vấn đề nộp tiền cũng không được giải bằng cách sửa lịch sử hàng.

## Tài liệu tham khảo

- [UPS Việt Nam — Schedule Collection](https://www.ups.com/ipr/schedule-pickup?loc=en_VN): đối chiếu các nhóm thông tin điểm lấy, người liên hệ, mã tracking và số kiện trên quy trình đặt lịch của một hãng cụ thể. Không dùng biểu mẫu này để suy mọi chính sách ủy quyền hoặc ngoại tuyến trong bài.
- [GS1 — Identification keys for physical locations and trading partners](https://support.gs1.org/support/solutions/articles/43000734491-which-gs1-identification-key-should-be-used-to-identify-physical-locations-or-trading-partners-): tra cứu vai trò GLN trong định danh bên tham gia và địa điểm, không nhầm mã nhận diện với bằng chứng thẩm quyền của người giao.
- [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): tham khảo mô hình sự kiện theo đối tượng, địa điểm và thời gian; phân biệt thông tin thời điểm sự việc với thời điểm ghi nhận. Các quy tắc quyền giao, 10/15 phút ngoại tuyến và COD trong bài là chính sách minh họa riêng, không phải yêu cầu của EPCIS.
