# Điều kiện đề nghị chuyển hoàn sau khi không thể giao

> **Trọng tâm bài học:** Xác định khi nào phần hàng chưa giao được phép lập đề nghị chuyển hoàn từ chính sách, lịch sử lần giao và bằng chứng thực tế. **Nguyên tắc cốt lõi:** Một lần giao thất bại hoặc một lần quét mã không tự tạo quyền hoàn; quyết định phải đúng phạm vi kiện, đúng thẩm quyền và không làm sai POD, tiền COD hay trách nhiệm giữ hàng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt một sự kiện giao thất bại với điều kiện đủ để lập đề nghị chuyển hoàn.
2. Xác định đúng đơn hàng, kiện hàng, vận đơn và lần giao bị ảnh hưởng.
3. Chuyển chính sách giao lại, lưu giữ và xác nhận của người gửi thành quy tắc quyết định có thể kiểm tra.
4. Xử lý đề nghị trong các tình huống giao một phần, quét trùng, mất kết nối, sự kiện đến sai thứ tự và lệch COD.
5. Viết tiêu chí nghiệm thu dựa trên nhật ký quét mã, bằng chứng giao hàng và bảng kê thu hộ.

## 1. Đề nghị chuyển hoàn là một quyết định nghiệp vụ, không phải một lần quét mã

Trong logistics, một lần giao không thành công chưa đủ để kết luận hàng phải quay về người gửi. Người nhận có thể hẹn lại, địa chỉ có thể cần xác minh, kiện hàng có thể đang ở sai tuyến, hoặc bằng chứng giao đã tồn tại nhưng thiết bị của nhân viên chưa đồng bộ. Nếu cứ ghi nhận “không giao được” là tạo lệnh hoàn, doanh nghiệp có thể hoàn nhầm hàng vẫn còn khả năng giao, tính sai phí và phát sinh tranh chấp thu hộ.

**Đề nghị chuyển hoàn** là việc một vai trò được phân quyền lập yêu cầu xem xét đưa hàng về một đích hoàn đã được xác định, dựa trên lý do không thể giao và bộ bằng chứng đủ điều kiện. Nó khác với:

- **Ghi nhận giao không thành công:** phản ánh kết quả của một lần giao cụ thể.
- **Duyệt chuyển hoàn:** cho phép bắt đầu quy trình hoàn theo thẩm quyền và chính sách áp dụng.
- **Bàn giao hàng hoàn:** chuyển trách nhiệm giữ hàng giữa những bên tham gia vận hành.
- **Hoàn tất hoàn:** xác nhận đích hoàn đã nhận đúng hàng theo quy tắc của dịch vụ.

Bài học tập trung vào câu hỏi: **Khi nào được lập đề nghị chuyển hoàn sau khi không thể giao, cho đúng đối tượng hàng, đúng bằng chứng và đúng thời điểm?** Phạm vi là hàng hóa thông thường, không nguy hại và các thao tác được các bên có thẩm quyền cho phép. Các con số và mã trong ví dụ là giả định học tập, không phải tiêu chuẩn bắt buộc của mọi đơn vị vận chuyển.

## 2. Xác định đúng đối tượng trước khi xét điều kiện

### 2.1. Bốn khái niệm không được dùng thay nhau

| Khái niệm | Ý nghĩa trong bài | Liên quan đến đề nghị chuyển hoàn |
|---|---|---|
| Đơn hàng | Cam kết mua bán hoặc yêu cầu thực hiện của chủ hàng; có thể gồm nhiều dòng hàng | Không tự động là đơn vị nhỏ nhất được chuyển hoàn |
| Kiện hàng | Đơn vị vật lý được đóng gói, gắn mã và bàn giao trong mạng lưới | Phải biết kiện nào thực sự còn trong quyền kiểm soát để đề nghị hoàn |
| Vận đơn | Hồ sơ vận chuyển, liên kết dịch vụ, địa chỉ, bên gửi, bên nhận và các đối tượng được chuyên chở | Chứa hoặc tham chiếu chính sách áp dụng; không mặc định một vận đơn luôn bằng một kiện |
| Lần giao | Một nỗ lực giao cụ thể, có mã riêng, thời điểm, người thực hiện và kết quả | Là đơn vị dùng để đánh giá lịch sử giao; nhiều lần quét không đồng nghĩa nhiều lần giao |

BA cần làm rõ quan hệ thực tế giữa các đối tượng này trong dịch vụ. Một đơn hàng có thể tách thành nhiều vận đơn; một vận đơn có thể bao gồm nhiều kiện. Nếu hệ thống chỉ cho phép hoàn nguyên vận đơn trong khi thực tế có kiện đã giao, đó là xung đột nghiệp vụ cần xử lý, không phải lý do đổi toàn bộ vận đơn sang trạng thái hoàn.

Ví dụ, đơn `DH-601` gồm hai kiện `K-601A`, `K-601B`, được quản lý bằng hai vận đơn `VD-601A`, `VD-601B`. Kiện A đã giao hợp lệ, kiện B bị người nhận từ chối. Đề nghị chỉ được xét cho B. Không đổi đơn hàng thành “hoàn toàn bộ”, không hủy bằng chứng giao của A và không kéo nghĩa vụ COD của A sang B.

Nếu một vận đơn có nhiều kiện nhưng dịch vụ không cho phép tách hoàn, hệ thống phải đưa hồ sơ vào xử lý ngoại lệ. Chỉ được tạo đơn vị hoàn hoặc tách hồ sơ theo quy trình được phê duyệt, giữ liên kết truy vết với kiện gốc; không tự tách hàng hay gắn lại mã để vượt điều kiện hệ thống.

### 2.2. Tách các chiều trạng thái

Một trường trạng thái duy nhất thường không mô tả đủ tình hình. Nên phân biệt ít nhất:

| Chiều trạng thái | Ví dụ giá trị | Câu hỏi cần trả lời |
|---|---|---|
| Kết quả giao | Chưa giao, giao không thành công, đã giao một phần, đã giao | Người nhận đã nhận gì? |
| Vị trí và trách nhiệm giữ hàng | Nhân viên giao đang giữ, đã nhập lại kho giao, đang chờ xác minh bàn giao | Hàng ở đâu, ai chịu trách nhiệm? |
| Yêu cầu chuyển hoàn | Chưa có, chờ bổ sung, đã đề nghị, được duyệt, bị từ chối, đã hủy | Quyết định hoàn đang ở bước nào? |
| COD | Chưa phát sinh thu, đã thu chờ nộp, đã đối soát, đang có chênh lệch | Tiền liên quan đang ở trạng thái nào? |

“Đã đề nghị chuyển hoàn” không có nghĩa hàng đã nhập kho hoàn, đã được duyệt hoặc đã xóa nghĩa vụ thu hộ. Bốn chiều cần liên kết nhưng không được ghi đè lẫn nhau.

## 3. Biến chính sách thành các cổng điều kiện

Không nên đặt một quy tắc duy nhất kiểu “giao thất bại đủ hai lần thì hoàn” cho mọi khách hàng. Điều kiện có thể thay đổi theo gói dịch vụ, hợp đồng, vùng giao, lý do thất bại và chỉ dẫn hợp lệ của chủ hàng. BA cần chỉ ra nguồn chính sách, phiên bản và thời điểm hiệu lực của từng quy tắc.

### 3.1. Những câu hỏi phải chốt với vận hành và chủ chính sách

- Những lý do nào được phép đề nghị ngay, những lý do nào phải giao lại hoặc xác minh trước?
- Thế nào là một lần giao hợp lệ để tính vào ngưỡng? Việc liên hệ trước khi xuất tuyến có được tính không?
- Khoảng cách tối thiểu giữa hai lần giao là bao nhiêu? Hai cập nhật trong cùng một chuyến có bị coi là trùng không?
- Thời hạn giao lại, thời hạn lưu giữ và hạn phản hồi của chủ hàng tính từ mốc nào? Tính theo giờ liên tục, ngày làm việc hay lịch vận hành nào?
- Có cần chờ kết quả liên hệ người gửi hoặc xác nhận của người nhận không? Ai được xác nhận và xác nhận qua kênh nào?
- Một lịch hẹn lại hoặc thay đổi địa chỉ đã được chấp thuận có làm tạm dừng việc xét hoàn không?
- Điều kiện nào chỉ cho phép tạo yêu cầu chờ hàng nhập lại kho; điều kiện nào yêu cầu xác nhận nhập lại trước khi lập đề nghị?
- Dịch vụ có hỗ trợ giao, thu tiền và hoàn theo từng kiện hay chỉ theo toàn vận đơn?
- Ai được lập, duyệt, từ chối hoặc hủy đề nghị? Khi nào cần người có thẩm quyền xử lý ngoại lệ?
- Đích hoàn được lấy từ đâu, ai được đổi và cần xác minh thế nào nếu khác địa chỉ lấy hàng?

Không mặc định im lặng của chủ hàng là đồng ý. Chỉ sử dụng cơ chế xử lý khi hết hạn phản hồi nếu chính sách hoặc thỏa thuận áp dụng đã quy định rõ và có bằng chứng đã thực hiện đúng bước thông báo.

### 3.2. Sáu cổng kiểm tra đề nghị

| Cổng | Điều kiện cần kiểm tra | Khi chưa đạt |
|---|---|---|
| 1. Đúng đối tượng | Kiện/vận đơn có thật, còn phần chưa giao cần xét và không nằm trong đề nghị đang hiệu lực khác | Từ chối hoặc liên kết hồ sơ đã có; không tạo yêu cầu trùng |
| 2. Đúng lý do | Lý do không thể giao nằm trong danh mục được áp dụng và có bằng chứng phù hợp | Chờ bổ sung hoặc xác minh; không suy lý do từ ghi chú mơ hồ |
| 3. Đủ nghĩa vụ giao | Đã hoàn thành số lần giao, thời gian chờ hoặc điều kiện đặc thù theo đúng phiên bản chính sách | Tiếp tục giao/xác minh theo quy trình, chưa đề nghị hoàn |
| 4. Không có chỉ dẫn mâu thuẫn | Không có hẹn giao lại đang hiệu lực, thay đổi địa chỉ đã duyệt hoặc bằng chứng giao chưa xử lý | Tạm giữ quyết định để giải quyết mâu thuẫn |
| 5. Kiểm soát được hàng | Biết đối tượng hàng, vị trí và bên chịu trách nhiệm; đủ điều kiện kiểm nhận theo chính sách | Xác minh tồn/bàn giao hoặc mở sự cố nếu hàng chưa tìm thấy |
| 6. Đúng thẩm quyền và dữ liệu | Người lập có quyền; đích hoàn, hồ sơ liên hệ, nghĩa vụ COD và các ngoại lệ đã được ghi nhận theo quy tắc | Chờ bổ sung hoặc chuyển đúng vai trò xử lý |

Các cổng trên là khung phân tích, không ấn định mọi hệ thống phải kiểm tra theo đúng thứ tự đó. Điểm quan trọng là mỗi quyết định có thể giải thích bằng điều kiện và bằng chứng cụ thể.

### 3.3. Không ép mọi kết quả thành “được” hoặc “không được”

Nên có ba kết quả đánh giá:

- **Đủ điều kiện lập đề nghị:** các cổng bắt buộc đã đạt; người có quyền có thể tạo đề nghị. Đây chưa phải kết quả duyệt.
- **Chưa đủ điều kiện:** còn nghĩa vụ có thể thực hiện, chẳng hạn chưa đủ lần giao hoặc còn lịch hẹn lại hợp lệ. Trả về việc tiếp theo và mốc xét lại.
- **Tạm chờ xác minh:** dữ liệu thiếu hoặc mâu thuẫn, chẳng hạn có POD đến muộn, không rõ hàng ở đâu hoặc kết quả liên hệ chưa đồng bộ. Trả về nội dung cần làm rõ và người chịu trách nhiệm.

Cần phân biệt hai kết quả sau. “Chưa giao đủ lần” không cùng nguyên nhân với “không biết lần giao đã xảy ra hay chưa”. Không dùng thiếu bằng chứng làm bằng chứng rằng khách hàng đã từ chối.

## 4. Phân loại lý do và bộ bằng chứng

### 4.1. Lý do thất bại không tự quyết định hướng xử lý

| Tình huống | Bằng chứng nghiệp vụ cần xem | Hướng xét đề nghị |
|---|---|---|
| Không liên hệ được người nhận | Lịch sử liên hệ theo kênh được phép, lần giao hợp lệ, thời hạn chờ | Chỉ xét khi đã thực hiện nghĩa vụ liên hệ/giao lại theo chính sách |
| Người nhận từ chối nhận | Ghi nhận từ chối theo chuẩn được chấp nhận, đối tượng bị từ chối, thời điểm và nhân viên thực hiện | Có thể thuộc nhánh đề nghị sớm nếu chính sách cho phép; không bắt buộc mọi trường hợp phải giao lại |
| Địa chỉ thiếu hoặc không xác định được | Dữ liệu địa chỉ đã dùng, bước xác minh, phản hồi từ bên có quyền cập nhật | Ưu tiên làm rõ địa chỉ; chỉ xét hoàn khi nhánh xác minh đã kết thúc theo chính sách |
| Người nhận hẹn lại | Lịch hẹn, trạng thái chấp thuận, hạn hiệu lực | Chưa đề nghị khi lịch hợp lệ còn hiệu lực, trừ một chỉ dẫn thay thế được phép |
| Không thu được COD khi giao | Số tiền phải thu theo hồ sơ hiện hành, kết quả giao, xác nhận hàng vẫn chưa bàn giao | Phân biệt từ chối nghĩa vụ thanh toán với lỗi số tiền hoặc lỗi hệ thống; không tự đổi COD để giao |
| Tuyến chưa tiếp cận được hoặc giao sai tuyến | Nhật ký điều phối, vị trí giữ hàng, phương án giao tiếp được phê duyệt | Đây có thể là vấn đề vận hành cần khắc phục, không phải lỗi người nhận |
| Không tìm thấy hàng | Biên bản chênh lệch, lần quét và bàn giao gần nhất | Xử lý sự cố hàng thiếu; không ghi là chuyển hoàn vật lý |

Việc liên hệ, ghi hình hoặc lưu bằng chứng phải theo quy định của doanh nghiệp và quyền truy cập thích hợp. Chỉ thu thập dữ liệu cần cho quyết định, tránh đưa toàn bộ thông tin liên hệ cá nhân vào màn hình danh sách hay báo cáo rộng rãi.

### 4.2. Một bộ hồ sơ đề nghị tối thiểu

Bộ hồ sơ nên liên kết tới dữ liệu nguồn thay vì yêu cầu nhân viên chép lại mọi bằng chứng:

1. Mã đề nghị, đối tượng áp dụng và quan hệ với đơn hàng/vận đơn/kiện.
2. Mã lý do chuẩn hóa, ghi chú giải thích khi cần và danh sách bằng chứng liên quan.
3. Danh sách mã lần giao được tính, kết quả từng lần, những lần bị loại và lý do loại.
4. Kết quả liên hệ hoặc chỉ dẫn đã được xác thực của bên có quyền quyết định.
5. Chính sách áp dụng: mã, phiên bản, ngưỡng, cách tính thời gian và các điều kiện đã đạt.
6. Vị trí hàng được xác nhận gần nhất, người hoặc đơn vị chịu trách nhiệm, mã lần quét/biên bản bàn giao.
7. Tình trạng giao thực tế, POD liên quan, số tiền COD phải thu/đã thu và hồ sơ đối soát cần kiểm tra.
8. Đích hoàn được phép, người lập, thời điểm lập và người/nhóm tiếp nhận xử lý.
9. Các điểm đang chờ xác minh, quyền xử lý ngoại lệ và lịch sử quyết định nếu có.

Không nhất thiết mọi trường đều do nhân viên nhập. Dữ liệu lấy tự động vẫn phải chỉ ra được nguồn và thời điểm xác nhận. Một ảnh không đọc được mã kiện hoặc một dòng ghi chú “khách không nhận” không mặc nhiên đáp ứng mọi yêu cầu bằng chứng.

### 4.3. Thế nào là một lần giao được tính?

Một lần giao nên có mã nghiệp vụ ổn định như `LG-701-01`, gắn với đối tượng giao và nhiệm vụ được giao cho nhân viên. Việc có đủ điều kiện tính vào ngưỡng do chính sách quy định, nhưng BA cần kiểm tra các đặc điểm sau:

- Đúng kiện/vận đơn và đúng địa chỉ hợp lệ tại thời điểm thực hiện.
- Có thời điểm thực hiện, người thực hiện, kết quả và bằng chứng theo loại lý do.
- Không phải bản gửi lại của cùng sự kiện hoặc bản sửa của chính lần giao đó.
- Không bị vô hiệu hóa bằng một điều chỉnh đã được duyệt.
- Đáp ứng quy định về khoảng cách, lịch giao và điều kiện thực hiện nếu chính sách yêu cầu.

Không chỉ đếm số dòng có mã `DELIVERY_FAILED`. Hai lần đồng bộ cùng một kết quả không phải hai nỗ lực giao. Ngược lại, hai lần giao thực sự khác nhau không nên bị gộp chỉ vì có chung mã lý do.

## 5. Luồng đề nghị và các điểm khóa quyết định

### 5.1. Luồng nghiệp vụ tham khảo

```mermaid
flowchart TD
    A["Ghi nhận kết quả đúng lần giao"] --> B["Đối chiếu bằng chứng và trách nhiệm giữ hàng"]
    B --> C{"Dữ liệu có mâu thuẫn?"}
    C -->|Có| D["Tạm chờ xác minh và giao người xử lý"]
    D -->|Đã làm rõ| B
    C -->|Không| E{"Đủ các cổng theo chính sách?"}
    E -->|Chưa| F["Giao lại, xác minh địa chỉ hoặc chờ phản hồi"]
    F -->|Có kết quả mới hoặc đến hạn| B
    E -->|Đủ| G["Kiểm tra lại khi gửi và lập một đề nghị"]
    G --> H["Người có quyền kiểm tra lại khi duyệt"]
    H --> I{"Kết quả xem xét"}
    I -->|Cần bổ sung| D
    I -->|Từ chối| J["Lưu lý do và hướng xử lý tiếp"]
    I -->|Chấp thuận| K["Được duyệt, chuẩn bị quy trình hoàn"]
```

Trong mô hình này, việc lập đề nghị không tự phát sinh bằng chứng nhận hàng về kho và không tự chuyển người chịu trách nhiệm giữ hàng. Nếu chính sách cho phép lập đề nghị trong lúc nhân viên giao vẫn giữ kiện, hồ sơ phải nói rõ điều đó; không tạo sự kiện nhập kho giả.

### 5.2. Trạng thái của đề nghị khác trạng thái kiện

| Từ trạng thái | Sự kiện nghiệp vụ | Sang trạng thái | Điểm kiểm tra |
|---|---|---|---|
| Chưa có đề nghị | Người có quyền gửi hồ sơ đủ điều kiện | Đã đề nghị | Đánh giá lại dữ liệu hiện tại, kiểm tra trùng |
| Đã đề nghị | Người xử lý yêu cầu thêm bằng chứng | Chờ bổ sung | Ghi rõ nội dung, người bổ sung và hạn xử lý |
| Chờ bổ sung | Bằng chứng đã được cập nhật | Đã đề nghị | Đánh giá lại, không chỉ bật lại cờ đủ điều kiện cũ |
| Đã đề nghị | Người có quyền chấp thuận | Được duyệt | Kiểm tra lại giao thực tế, tồn hàng và chỉ dẫn có hiệu lực |
| Đã đề nghị | Người có quyền không chấp thuận | Bị từ chối | Giữ lý do và hướng xử lý tiếp theo |
| Đã đề nghị hoặc chờ bổ sung | Có chỉ dẫn hợp lệ làm mất căn cứ hoàn | Đã hủy | Người có quyền thực hiện; lưu lịch sử |

Đây là ví dụ mô hình trạng thái, không phải danh sách mã bắt buộc. Với đề nghị đã duyệt hoặc hàng đã bàn giao sang luồng hoàn, việc dừng hoàn phải theo quy trình tương ứng. Không cho phép nút hủy tùy ý làm hàng “quay về” vị trí cũ trên hệ thống.

### 5.3. Đánh giá lại tại thời điểm hành động

Kết quả đánh giá lúc mở màn hình có thể hết hiệu lực khi người dùng nhấn gửi. Trong khoảng đó, một thiết bị có thể đồng bộ POD hoặc điều phối viên đã duyệt lịch giao lại. Cần kiểm tra lại ít nhất ở các mốc:

- Khi gửi đề nghị.
- Khi duyệt đề nghị.
- Trước bước bàn giao vào luồng hoàn nếu đã phát sinh dữ kiện mới ảnh hưởng quyết định.

Về yêu cầu nghiệp vụ, hệ thống phải tránh hai người đồng thời tạo hai đề nghị đang hiệu lực cho cùng một đối tượng và phạm vi hoàn. Khi dữ liệu thay đổi, trả về nguyên nhân cụ thể để người thao tác hiểu cần làm gì, không chỉ báo “lỗi trạng thái”.

## 6. Nhật ký quét mã, mất kết nối và cập nhật sai thứ tự

### 6.1. Dữ liệu sự kiện cần đủ để giải thích lịch sử

Một nhật ký hữu ích cho xét hoàn thường cần:

| Nhóm dữ liệu | Ví dụ trường | Tác dụng vận hành |
|---|---|---|
| Nhận diện | Mã sự kiện, mã kiện, vận đơn, mã lần giao | Phân biệt gửi lại, sửa kết quả và giao mới |
| Thời gian | Thời điểm nghiệp vụ xảy ra, thời điểm máy chủ nhận, múi giờ | Hiểu sự kiện đến muộn và cách tính hạn |
| Nguồn | Nhân viên, thiết bị, kho/tuyến, nguồn tích hợp | Biết ai cần xác minh khi có mâu thuẫn |
| Nội dung | Loại sự kiện, lý do, kết quả, tham chiếu POD hoặc bàn giao | Xác định ảnh hưởng đến điều kiện hoàn |
| Điều chỉnh | Tham chiếu sự kiện được sửa, người duyệt, lý do sửa | Bảo toàn lịch sử thay vì xóa dấu vết |

Thời điểm thiết bị ghi nhận có thể sai hoặc thiếu độ tin cậy. Không chỉ sắp xếp theo thời điểm nghiệp vụ để kết luận; cần đối chiếu nhiệm vụ giao, thứ tự bàn giao, bằng chứng và các quy tắc kiểm tra đồng hồ đã thống nhất. Thời điểm máy chủ nhận cũng không chứng minh đó là lúc việc giao xảy ra.

### 6.2. Quét trùng và gửi lại sau mất kết nối

Ví dụ thiết bị gửi sự kiện `EV-801` của lần giao `LG-801-01`, nhận phản hồi chậm rồi gửi lại đúng sự kiện đó. Kết quả cần là:

- Lịch sử có thể lưu dấu đã nhận lại dữ liệu để vận hành tra cứu.
- Số lần giao hợp lệ vẫn là một.
- Số đề nghị đang hiệu lực không tăng.
- Không tạo thêm lượt thông báo, lượt hoàn hoặc khoản phí chỉ vì truyền lại.

Nếu nguồn gửi lại bằng mã sự kiện khác nhưng cùng mã lần giao và cùng kết quả, vẫn cần đối chiếu để không đếm hai lần. Nếu cùng mã lần giao nhưng nội dung mâu thuẫn, không âm thầm lấy bản đến sau làm đúng; chuyển xác minh hoặc áp dụng quy trình điều chỉnh có thẩm quyền.

### 6.3. POD đến sau đề nghị

Giả sử lần giao thực tế thành công lúc 14:10, thiết bị mất kết nối. Lúc 14:20, nhân viên kho dựa trên dữ liệu cũ lập đề nghị hoàn. Đến 14:35, POD mới được đồng bộ.

Không được bỏ POD chỉ vì thời điểm nhận của nó muộn hơn đề nghị. Cần xác minh POD thuộc đúng kiện, đúng lần giao và có hợp lệ không. Trong khi xác minh, chặn bước duyệt hoặc bàn giao hoàn cho đối tượng đang mâu thuẫn theo quy trình. Nếu POD hợp lệ, căn cứ đề nghị không còn; người có quyền hủy hoặc xử lý điều chỉnh đề nghị và cập nhật các bên liên quan. Nếu hàng đã đi vào luồng hoàn, mở ngoại lệ để xác định hàng thực tế thay vì tự sửa trạng thái như chưa có bàn giao.

Ngược lại, một cập nhật thất bại đến muộn không được tự động ghi đè kết quả giao đã xác nhận. Mục tiêu là phản ánh sự thật nghiệp vụ có bằng chứng, không phải chọn thông điệp đến cuối cùng.

### 6.4. Mất kết nối không có nghĩa là không giao

Khi một thiết bị chưa đồng bộ, hệ thống có thể thiếu cả lần giao thất bại lẫn giao thành công. Chính sách cần quy định cách xác minh trước khi hoàn, người xử lý và thời gian chờ, thay vì để hàng treo vô hạn hoặc tự hoàn ngay khi hết một bộ đếm kỹ thuật. Trạng thái “chờ xác minh đồng bộ” phải khác với “không liên hệ được khách”.

## 7. Giao một phần và COD: xét đúng phần hàng, không xóa nghĩa vụ tiền

### 7.1. Giao một phần phải có phạm vi được phép

Chỉ xét giao một phần nếu dịch vụ cho phép và có cách nhận diện phần được giao/phần còn lại. Với hàng đã đóng kiện không được tách, BA không mặc định nhân viên có quyền mở kiện để giao một vài sản phẩm.

Hồ sơ cần chỉ ra:

- Kiện hoặc đơn vị giao nào đã được nhận và POD tương ứng.
- Kiện nào còn lại, ở đâu và ai đang giữ.
- Số tiền phải thu cho từng phần theo chỉ dẫn hợp lệ.
- Đề nghị hoàn áp dụng cho phần nào và phần nào tuyệt đối không bị thay đổi.

Trạng thái tổng hợp của đơn hàng cần thể hiện kết quả hỗn hợp, chẳng hạn “một phần đã giao, một phần đang xét hoàn”, thay vì đổi tất cả sang “giao thất bại”.

### 7.2. Ba con số COD không được nhập làm một

| Con số | Ý nghĩa | Nguồn đối chiếu |
|---|---|---|
| COD phải thu | Số tiền được yêu cầu thu cho phần giao tương ứng | Chỉ dẫn thu hộ đang hiệu lực và lịch sử thay đổi có quyền |
| COD đã thu | Số tiền thực tế được ghi nhận từ người nhận | Bằng chứng thu và kết quả giao theo quy trình |
| COD đã nộp/được đối soát | Số tiền đã bàn giao hoặc được tài chính xác nhận | Bảng kê COD, biên bản giao nhận tiền, kết quả đối soát |

Hàng chưa giao và chưa thu có thể có COD đã thu bằng 0. Hàng đã giao nhưng nhân viên nộp thiếu tiền lại là vấn đề thu hộ, không phải lý do chuyển hoàn kiện đã được nhận. Không sửa POD thành “thất bại” để làm khớp tiền; không bù chênh lệch bằng tiền thu của một vận đơn khác.

Có chênh lệch COD không mặc nhiên chặn mọi đề nghị hoàn. BA phải tách rõ:

- Chênh lệch làm **không xác định được hàng đã giao hay chưa** hoặc chưa xác định đúng nghĩa vụ cho phần hàng: cần xác minh trước khi quyết định.
- Chênh lệch tiền của **phần đã giao độc lập**, còn kiện cần hoàn đã được xác nhận chưa giao: có thể xử lý song song nếu chính sách cho phép; không xóa hồ sơ chênh lệch.
- Tiền đã thu nhưng sau đó cần trả lại do giao không hoàn tất: xử lý hoàn tiền theo quy trình có thẩm quyền, không tự coi việc lập đề nghị hoàn hàng là đã hoàn tiền.

### 7.3. Ví dụ giao một phần có đối soát

Đơn `DH-601` có hai kiện độc lập, mỗi kiện một vận đơn; dịch vụ cho phép giao và hoàn tách biệt. Chỉ dẫn hợp lệ quy định COD của A là 300.000 đồng, B là 200.000 đồng. A đã giao có POD hợp lệ và ghi nhận thu 300.000 đồng. B bị từ chối, chưa thu, đã nhập lại kho giao đủ bằng chứng. Chính sách cho phép đề nghị ngay khi có bằng chứng từ chối hợp lệ.

Kết quả:

- Có thể lập đề nghị cho B sau khi các cổng còn lại đạt; COD đã thu của B là 0.
- A giữ nguyên kết quả đã giao và nghĩa vụ nộp 300.000 đồng.
- Nếu bảng kê tiền của A mới ghi nhận 280.000 đồng, chênh lệch cần làm rõ là 20.000 đồng. Không chuyển 20.000 đồng sang B và không sửa COD phải thu của B thành 180.000 đồng.
- Nếu chính sách cho phép tách xử lý, hồ sơ hoàn B đi tiếp, còn chênh lệch của A vẫn có người chịu trách nhiệm theo dõi riêng.

## 8. Bảng quyết định mẫu cho BA

Giả định của bảng sau: dịch vụ xét theo từng kiện; nhánh không liên hệ được yêu cầu hai lần giao hợp lệ vào hai ngày vận hành khác nhau và đã hết thời hạn phản hồi chủ hàng; nhánh từ chối hợp lệ được đề nghị ngay. Cả hai nhánh đều cần xác định được vị trí hàng, đích hoàn và không có mâu thuẫn giao thực tế. Đây chỉ là bộ quy tắc minh họa.

| Ca | Dữ kiện chính | Kết quả đánh giá | Việc tiếp theo |
|---|---|---|---|
| A | Không liên hệ được; hai bản gửi của cùng một lần giao | Chưa đủ điều kiện | Không tăng bộ đếm; tiếp tục nghĩa vụ giao theo lịch |
| B | Hai lần giao hợp lệ, khác ngày; chủ hàng vẫn còn hạn phản hồi | Chưa đủ điều kiện | Chờ đến mốc chính sách; ghi rõ thời điểm xét lại |
| C | Hai lần giao hợp lệ; hết hạn; có lịch hẹn lại đã chấp thuận còn hiệu lực | Chưa đủ điều kiện | Thực hiện/xử lý lịch hẹn trước khi xét hoàn |
| D | Từ chối có bằng chứng; hàng và đích hoàn được xác nhận; không có đề nghị khác | Đủ điều kiện lập đề nghị | Gửi hồ sơ đến người có quyền duyệt |
| E | Bằng chứng từ chối mâu thuẫn với POD cùng kiện đang chờ xác minh | Tạm chờ xác minh | Xác minh giao thực tế, không tự ưu tiên lý do thất bại |
| F | Đủ nghĩa vụ giao nhưng không tìm thấy kiện tại vị trí ghi nhận | Tạm chờ xác minh | Đối chiếu bàn giao, mở sự cố nếu xác nhận thiếu |
| G | Cùng kiện đã có đề nghị đang hiệu lực | Không tạo đề nghị mới | Hiển thị và xử lý hồ sơ hiện hữu |
| H | Kiện đã giao có POD hợp lệ, bảng kê COD thiếu tiền | Không đủ căn cứ hoàn kiện | Mở/duy trì xử lý chênh lệch thu hộ |

Bảng quyết định thực tế nên ghi thêm mã quy tắc, chủ sở hữu chính sách và phiên bản để người duyệt hiểu vì sao một ca đủ điều kiện ở thời điểm này nhưng ca khác không đủ. Nếu cho phép ngoại lệ, cần nêu ai có quyền, căn cứ nào bắt buộc và phần kiểm soát nào không được bỏ qua. Ngoại lệ không cho phép tạo bằng chứng không có thật.

## 9. Từ điều kiện nghiệp vụ đến tiêu chí nghiệm thu

Tiêu chí nghiệm thu cần kiểm tra kết quả trên cả hàng, đề nghị, lịch sử và tiền. Không chỉ kiểm tra giao diện có hiện nút “Chuyển hoàn” hay không.

### 9.1. Các tình huống kiểm tra trọng yếu

| Tình huống | Dữ kiện kiểm thử | Kết quả cần nghiệm thu |
|---|---|---|
| Đủ điều kiện bình thường | Kiện chưa giao, đủ lần giao hợp lệ, hết hạn, bằng chứng và vị trí hợp lệ | Tạo đúng một đề nghị; lưu căn cứ, phiên bản chính sách và người lập; chưa tự đánh dấu hoàn tất hoàn |
| Quét trùng | Gửi lại cùng sự kiện và cùng mã lần giao | Bộ đếm lần giao không tăng; không có đề nghị, phí hoặc thông báo nghiệp vụ trùng |
| Mã sự kiện khác nhưng cùng lần giao | Hai sự kiện cùng kết quả thuộc một lần giao | Chỉ tính một lần; vẫn tra cứu được nguồn dữ liệu |
| Điều chỉnh kết quả | Một lần giao thất bại được sửa theo quyền và có lý do | Tính lại căn cứ; giữ cả lịch sử cũ và điều chỉnh; không xóa dấu vết |
| Sự kiện đến muộn | POD hợp lệ đến sau khi đã đề nghị | Chặn bước tiếp theo theo quy trình và đưa ra xử lý; không tự ghi đè POD bằng đề nghị cũ |
| Sai thứ tự đồng bộ | Thất bại của lần trước đến sau thành công của lần sau | Không tự hạ trạng thái đã giao; ghi nhận sự kiện đúng lần giao |
| Thiếu bằng chứng do mất kết nối | Chưa xác định có kết quả giao hay không | Trạng thái chờ xác minh, nêu người xử lý và dữ kiện thiếu; không gán lý do khách từ chối |
| Giao một phần | A đã giao; B đủ điều kiện; dịch vụ cho phép tách | Chỉ đề nghị B; POD và tiền của A giữ nguyên |
| Lệch COD phần đã giao | POD hợp lệ; tiền đã nộp thiếu so với đã thu | Không đổi sang hoàn hàng; tạo hoặc liên kết ngoại lệ COD theo quy trình |
| Gửi đồng thời | Hai người gửi yêu cầu cho cùng kiện, cùng phạm vi | Chỉ một đề nghị đang hiệu lực; người còn lại được dẫn tới hồ sơ đó |
| Hẹn lại phát sinh trước khi gửi | Màn hình mở lúc đủ điều kiện; lịch hẹn được duyệt trước thao tác gửi | Kiểm tra lại và từ chối/tạm dừng có lý do; không dùng kết quả kiểm tra cũ |
| Không đủ quyền | Vai trò không được lập hoặc duyệt | Không đổi trạng thái; ghi nhận truy vết theo quy định |
| Chỉ có sự kiện quét, chưa có nhận hàng | Mã kiện được quét nhưng bàn giao chưa được xác nhận theo chính sách | Không tự chuyển trách nhiệm giữ hàng hoặc ghi nhận đã nhập kho |

### 9.2. Mẫu tiêu chí diễn đạt đầy đủ

**Giao thất bại bị gửi lặp**

- Cho trước kiện `K-701` mới có một lần giao hợp lệ `LG-701-01`, còn chính sách yêu cầu hai lần giao hợp lệ.
- Khi hệ thống nhận lại kết quả thất bại của `LG-701-01` do thiết bị gửi lặp.
- Thì số lần giao hợp lệ vẫn là một, kiện chưa đủ điều kiện theo nhánh số lần giao, không tự tạo đề nghị và có thể truy ra bản gửi lặp.

**Dữ liệu mới xuất hiện khi đang duyệt**

- Cho trước đề nghị `DN-702` đang chờ duyệt và chưa có bàn giao vào luồng hoàn.
- Khi người duyệt thao tác sau lúc một POD cùng kiện đã được đồng bộ nhưng chưa xác minh.
- Thì hệ thống không tự duyệt theo bộ dữ liệu cũ; hiển thị mâu thuẫn, đưa về xử lý xác minh theo quyền và giữ nguyên lịch sử phát sinh.

**Hoàn một phần không làm sai COD**

- Cho trước A đã giao và thu 300.000 đồng, B chưa giao và chưa thu; hai kiện thuộc phạm vi được phép xử lý tách biệt.
- Khi lập đề nghị hợp lệ cho B.
- Thì A không bị chuyển sang hoàn; số tiền đã thu của A không đổi; đề nghị B tham chiếu đúng chỉ dẫn COD của B và không tự sinh nghiệp vụ hoàn tiền cho A.

## Sản phẩm mẫu: hồ sơ đề nghị cho đúng phần chưa giao

**Bối cảnh và đầu vào.** Tiếp tục ví dụ `DH-601` ở mục 7.3: hai kiện `K-601A`/`K-601B` đi bằng `VD-601A`/`VD-601B`, được phép giao và hoàn riêng. Bổ sung các dữ kiện giả định để hoàn thiện hồ sơ: ngày 14/06, giờ Việt Nam, A giao lúc 09:50 với `POD-601A` và thu 300.000 đồng; B bị từ chối trước bàn giao lúc 10:00 trong lần giao `LG-601B-01`, có bằng chứng `TC-601B` hợp lệ. Sự kiện `EV-601B` ghi kết quả B; bản gửi lại cùng sự kiện không phải lần giao thứ hai. B chưa thu COD; kho `KHO-G01` xác nhận nhận lại nguyên kiện lúc 12:00 bằng `BG-601B`.

Chính sách học tập `CS-TC-v1` cho phép đề nghị ngay khi có từ chối hợp lệ và kho đã nhận lại hàng; phải có đích hoàn được xác minh, không có hẹn lại, POD mâu thuẫn hoặc đề nghị đang hiệu lực. Đích `D-601` do chủ hàng xác nhận qua kênh được phép; nhân viên `NV-601` có quyền lập, `DP-601` có quyền duyệt. Các kiểm tra không mâu thuẫn đều đạt. Bảng kê `BK-601A` chỉ ghi A đã nộp 280.000 đồng; chính sách cho phép xử lý chênh lệch này độc lập với B.

**Luồng đầu-cuối trong phạm vi xét đề nghị:** tiếp nhận kết quả A/B → loại bản gửi lặp của B → xác nhận bàn giao B cho kho → đánh giá sáu cổng → kiểm tra lại lúc gửi 12:10 → tạo `DN-601B` → người duyệt kiểm tra lại lúc 12:20 → lưu quyết định chấp thuận. Điểm kết thúc của ca là *đề nghị được duyệt*, chưa phải hàng đã được vận chuyển hoặc người gửi đã nhận lại.

### Hồ sơ đầu ra hoàn chỉnh ở mốc 12:20

| Trường nghiệp vụ | Giá trị / bằng chứng trong hồ sơ |
|---|---|
| Nhận diện và phạm vi | `DN-601B`; đơn `DH-601`; chỉ `VD-601B` / `K-601B`; không gồm A |
| Lý do và lần giao | Người nhận từ chối trước bàn giao; `LG-601B-01`; tính một lần, bản gửi lại `EV-601B` bị loại khỏi bộ đếm |
| Căn cứ chính sách | `CS-TC-v1`, nhánh từ chối hợp lệ; không yêu cầu thêm lần giao trong nhánh này |
| Bằng chứng lý do | `TC-601B` và `EV-601B` liên kết đúng kiện, lần giao, người thực hiện và thời điểm 10:00 |
| Hàng và trách nhiệm | B chưa giao; kho `KHO-G01` giữ theo `BG-601B` lúc 12:00; không phát sinh bàn giao mới chỉ vì duyệt |
| Chỉ dẫn và đích hoàn | `D-601` đã xác minh; không có hẹn lại hoặc chỉ dẫn thay thế có hiệu lực tại hai mốc kiểm tra |
| POD và tính duy nhất | Không có POD của B cần xác minh; không có đề nghị khác đang hiệu lực cùng phạm vi |
| COD của B | Chỉ dẫn phải thu gốc 200.000 đồng; đã thu 0 đồng, đã nộp 0 đồng; không tự tạo giao dịch hoàn tiền |
| Bảo toàn phần A | A giữ `POD-601A`, phải thu/đã thu 300.000 đồng; `BK-601A` đã nộp 280.000 đồng |
| Ngoại lệ COD độc lập | Chênh lệch A 20.000 đồng, liên kết hồ sơ `CL-601A` do nhóm đối soát phụ trách; vẫn đang mở |
| Quyền và quyết định | `NV-601` lập 12:10; `DP-601` duyệt 12:20; lưu hai lần đánh giá và nguồn dữ liệu tương ứng |
| Trạng thái sau ca | Đề nghị: được duyệt; B: chưa giao, đang ở kho giao; chưa có bằng chứng hoàn tất hoàn |

### Phân tích lựa chọn thiết kế và tiêu chí nghiệm thu

1. **Khóa phạm vi theo kiện/vận đơn được phép tách:** vì A đã giao, không thể dùng trạng thái tổng của đơn để thay kết quả A. **Cho trước** dữ kiện trên, **khi** duyệt `DN-601B`, **thì** chỉ B thuộc phạm vi hoàn; `POD-601A` và COD của A không đổi.
2. **Dùng mã lần giao thay số dòng quét:** vì bản truyền lại không làm phát sinh nỗ lực giao. **Cho trước** `EV-601B` đã nhận, **khi** nhận lại cùng dữ liệu, **thì** số lần giao B vẫn bằng một và không tạo thêm đề nghị hay phí.
3. **Lưu chứng từ hàng tách khỏi chứng từ tiền:** `BG-601B` xác nhận kho giữ B, còn `BK-601A` chứng minh số tiền A đã nộp. **Cho trước** chênh lệch A 20.000 đồng, **khi** đề nghị B được duyệt, **thì** `CL-601A` vẫn mở, không giảm COD của B để bù thiếu.
4. **Đánh giá lại ở thời điểm hành động:** kết quả lúc mở hồ sơ có thể đã cũ. Mỗi lần gửi/duyệt lưu phiên bản chính sách và căn cứ để người sau kiểm chứng, không chỉ lưu cờ “đạt”.

**Nhánh ngoại lệ:** nếu POD của B đồng bộ lúc 12:15, phản ánh một lần giao khi thiết bị mất kết nối, lần duyệt 12:20 phải chuyển sang chờ xác minh và chưa chấp thuận. Người phụ trách xác minh đúng kiện, lần giao, nguồn POD và tình trạng hàng vì đang mâu thuẫn với `BG-601B`. Nếu POD hợp lệ, người có quyền hủy/điều chỉnh căn cứ đề nghị và xử lý mâu thuẫn bàn giao; nếu POD sai, sửa theo quyền, giữ dấu vết rồi đánh giá lại. Không tự bỏ POD hoặc tạo biên bản nhập kho khác để làm hồ sơ khớp.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đếm hai dòng thất bại là hai lần giao | Nhầm sự kiện đồng bộ với nỗ lực giao; hàng có thể bị hoàn sớm | Sai: đếm dòng `DELIVERY_FAILED` → Đúng: đếm mã lần giao hợp lệ, loại bản gửi lặp và bản điều chỉnh |
| Gán mọi thất bại thành “người nhận từ chối” | Không tách lý do; lỗi điều phối bị đẩy cho khách, kích hoạt sai nhánh hoàn sớm | Dùng danh mục lý do và bằng chứng tương ứng; sai tuyến phải xác minh điều phối, không ghi nhận từ chối thay khách |
| Lấy bản tin nhận cuối làm trạng thái đúng | Bỏ qua mất kết nối; thất bại cũ có thể ghi đè POD hợp lệ | Đối chiếu lần giao, thời điểm nghiệp vụ, nguồn và chứng từ; có mâu thuẫn thì chờ xác minh, không ưu tiên bản đến cuối |
| Đề nghị ở cấp đơn dù chỉ B chưa giao | Nhầm quan hệ đơn–kiện–vận đơn; A mất kết quả đã giao | Ghi rõ kiện và vận đơn nằm trong phạm vi; nếu dịch vụ không cho tách thì mở ngoại lệ được phê duyệt, không tự sửa A |
| Đủ hai lần là bật ngay nút hoàn | Chỉ kiểm tra bộ đếm, bỏ hạn phản hồi, hẹn lại, đích hoàn và quyền; quyết định thiếu căn cứ | Áp đủ sáu cổng và kiểm tra lại khi gửi/duyệt; trả việc tiếp theo và mốc xét lại nếu chưa đạt |
| Giảm COD của B để khép thiếu tiền A | Gộp nghĩa vụ tiền khác vận đơn; che chênh lệch và sai trách nhiệm | Sai: chuyển thiếu 20.000 đồng A sang B → Đúng: giữ COD B, mở hồ sơ chênh lệch A và người phụ trách riêng |
| Tạo đề nghị là tự ghi kho đã nhận | Nhầm quyết định với bàn giao vật lý; không biết ai đang giữ hàng | Chỉ đổi trách nhiệm khi có chứng từ kiểm nhận đúng chính sách; đề nghị tham chiếu bàn giao, không thay thế bàn giao |
| Xóa/sửa lần giao để đạt ngưỡng hoàn | Cho phép sửa không kiểm soát; mất dấu vết và làm sai chứng cứ | Giữ lịch sử gốc, liên kết bản điều chỉnh, lý do và người có quyền; tính lại điều kiện, không tạo bằng chứng không có thật |

## Bài thực hành

Các ca dưới đây độc lập. Không cộng số lần giao hoặc số tiền giữa các ca. Chỉ dùng những giả định đã nêu; nếu thiếu điều kiện bắt buộc, cần chỉ rõ thay vì tự bổ sung bằng chứng.

### Bài 1. Đủ hai dòng thất bại nhưng đã đủ hai lần giao chưa?

Chính sách `CS-KL-v1` cho phép đề nghị với lý do không liên hệ được khi có hai lần giao hợp lệ vào hai ngày vận hành khác nhau, đã hết hạn phản hồi chủ hàng, không có hẹn lại còn hiệu lực và hàng đã được kho giao nhận lại. Giờ dùng trong ca là giờ Việt Nam.

Nhật ký của kiện `K-901`:

| Thời điểm nghiệp vụ | Thời điểm nhận tại hệ thống | Sự kiện |
|---|---|---|
| Ngày 12/06, 09:20 | Ngày 12/06, 09:21 | `EV-901A`, lần giao `LG-901-01`, không liên hệ được, bằng chứng hợp lệ |
| Ngày 12/06, 09:20 | Ngày 12/06, 09:28 | Gửi lại `EV-901A`, cùng nội dung |
| Ngày 13/06, 15:00 | Ngày 13/06, 15:05 | `EV-901B`, lần giao `LG-901-02`, không liên hệ được, bằng chứng hợp lệ |
| Ngày 13/06, 17:00 | Ngày 13/06, 17:01 | Kho giao xác nhận nhận lại đúng kiện |

Thông báo cho chủ hàng đã được thực hiện đúng quy trình; hạn phản hồi theo hồ sơ là 18:00 ngày 13/06. Không có hẹn lại hoặc chỉ dẫn mới, COD chưa thu, đích hoàn đã xác minh, người lập có quyền và chưa có đề nghị khác.

**Yêu cầu:** Xác định số lần giao được tính; đánh giá lúc 17:30 và 18:05 ngày 13/06; nêu việc hệ thống cần kiểm tra lại khi gửi đề nghị.

### Bài 2. Có thể hoàn B để khép chênh lệch tiền của A không?

Đơn `DH-902` có hai kiện A và B với hai vận đơn riêng; dịch vụ cho phép giao và hoàn tách biệt. A đã giao có POD hợp lệ, phải thu và đã thu 450.000 đồng, bảng kê đã nộp 430.000 đồng. B phải thu 150.000 đồng nhưng bị từ chối trước bàn giao; chưa thu tiền và đã về kho giao. Chính sách cho phép đề nghị ngay cho B khi bằng chứng từ chối hợp lệ và không bắt buộc chờ xử lý chênh lệch tiền của vận đơn A. Các cổng còn lại của B đều đạt.

**Yêu cầu:** Nêu phạm vi đề nghị, số chênh lệch cần xử lý và những dữ liệu không được thay đổi để làm khớp bảng kê.

### Bài 3. POD đến sau lúc lập đề nghị

Kiện `K-903` có đề nghị lập lúc 10:15 từ dữ liệu cũ. Đến 10:25, thiết bị đồng bộ POD cho biết đã giao lúc 10:00. Chưa có bàn giao vào luồng hoàn. Tính hợp lệ của POD chưa được xác minh.

**Yêu cầu:** Có được tiếp tục duyệt không? Phải xác minh những gì? Nếu POD hợp lệ thì căn cứ hoàn còn không?

### Bài 4. Thiết kế kiểm soát khi hai người cùng gửi và dữ liệu vừa thay đổi

Chính sách giả định `CS-904-v1` yêu cầu: kiện chưa giao có bằng chứng từ chối hợp lệ, đã được kho kiểm nhận, đích hoàn xác minh, không có hẹn lại được duyệt còn hiệu lực; chỉ một đề nghị đang hiệu lực cho cùng kiện/phạm vi. Mọi điều kiện phải được đánh giá lại khi gửi. Vai trò `NV-904A` và `NV-904B` đều có quyền lập.

Kiện `K-904` có bằng chứng từ chối hợp lệ lúc 08:00, COD chưa thu, biên bản kho nhận lúc 09:00, đích hoàn đã xác minh; không có POD mâu thuẫn. Cả hai người mở màn hình lúc 09:30 khi chưa có đề nghị. Điều phối duyệt lịch hẹn lại lúc 09:31, có hiệu lực đến 17:00 cùng ngày. Hai người cùng nhấn gửi lúc 09:32.

**Yêu cầu:** (1) Viết bảng quyết định cho mốc 09:32 và hành động tiếp theo, không tự xem lịch hẹn đã hết. (2) Nêu ít nhất sáu trường căn cứ cần lưu. (3) Viết hai tiêu chí Cho trước–Khi–Thì: một cho lịch hẹn vừa phát sinh; một cho nhánh độc lập giả định *không có lịch hẹn ở 09:31, các cổng đều đạt* nhưng vẫn có hai người gửi đồng thời.

## Câu hỏi tự kiểm tra

1. Vì sao “đã đề nghị”, “được duyệt” và “hoàn tất hoàn” không thể là một trạng thái duy nhất?
2. Một vận đơn chứa nhiều kiện, có kiện đã giao; cần xác định điều gì trước khi cho hoàn phần còn lại?
3. Hai sự kiện có mã khác nhau nhưng cùng mã lần giao có nhất thiết được tính hai lần không? Vì sao?
4. Hết hạn phản hồi chủ hàng có tự đồng nghĩa được hoàn không?
5. Khi thời điểm máy chủ nhận khác thời điểm nghiệp vụ, vì sao không thể dùng một mốc đơn lẻ để chọn kết quả giao đúng?
6. Trong trường hợp nào chênh lệch COD phải làm tạm chờ xác minh đề nghị, thay vì chỉ xử lý tiền song song?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

Có hai lần giao hợp lệ, không phải ba: bản gửi lại `EV-901A` không tạo thêm lần giao. Lúc 17:30, chưa đủ điều kiện vì hạn phản hồi vẫn còn, dù hàng đã về kho và đã đủ số lần giao. Lúc 18:05, có thể lập đề nghị theo giả định đã cho, nếu kiểm tra lại vẫn không có phản hồi, hẹn lại, POD hay đề nghị đang hiệu lực mới phát sinh. Hồ sơ phải lưu được `LG-901-01`, `LG-901-02`, hạn 18:00, bằng chứng nhận lại hàng và phiên bản `CS-KL-v1`. Việc tạo đề nghị chưa phải duyệt hoàn.

### Bài 2

Chỉ B đủ phạm vi đề nghị. Chênh lệch của A là 450.000 − 430.000 = **20.000 đồng**, cần hồ sơ đối soát riêng với người phụ trách. Không đổi A thành giao thất bại, không chuyển 20.000 đồng sang B, không giảm COD phải thu của B và không đánh dấu toàn đơn đã hoàn. COD đã thu của B vẫn là 0. Với chính sách đã cho, xử lý đề nghị B và chênh lệch A có thể diễn ra song song.

### Bài 3

Chưa tiếp tục duyệt theo căn cứ cũ. Cần kiểm tra đúng kiện, đúng lần giao, nguồn và bằng chứng POD, độ tin cậy của thời điểm, đối tượng nhận theo quy trình và tình trạng hàng thực tế. Không khẳng định POD đúng chỉ dựa trên một mốc giờ, nhưng cũng không bỏ nó vì đến muộn. Nếu POD hợp lệ thì căn cứ “không thể giao” của đề nghị không còn; người có quyền xử lý hủy/điều chỉnh đề nghị, đồng thời đối chiếu nghĩa vụ COD nếu có. Không xóa lịch sử đã lập đề nghị.

### Bài 4

| Nhánh | Đánh giá khi gửi 09:32 | Kết quả và việc tiếp theo |
|---|---|---|
| Dữ kiện chính: hẹn lại duyệt 09:31 | Cổng không có hẹn lại còn hiệu lực không đạt, dù bằng chứng từ chối và nhận kho đã đủ | Cả hai yêu cầu chưa được tạo đề nghị; trả lý do và liên kết lịch hẹn. Điều phối thực hiện hoặc xử lý lịch hẹn theo quyền; chỉ xét lại khi có căn cứ mới, không tự coi 17:00 là đủ mọi điều kiện |
| Nhánh độc lập không phát sinh hẹn lại | Các cổng đều đạt; cần kiểm soát tạo trùng cùng phạm vi | Chỉ một đề nghị đang hiệu lực được tạo; người còn lại nhận liên kết hồ sơ đó, không có đề nghị/phí/thông báo nghiệp vụ thứ hai |

Căn cứ cần lưu gồm mã kiện và phạm vi; mã lần giao và bằng chứng từ chối; biên bản kho nhận và bên giữ hàng; mã/phiên bản chính sách; đích hoàn và nguồn xác minh; trạng thái/mã lịch hẹn tại thời điểm gửi; trạng thái POD và COD; người gửi và thời điểm; kết quả kiểm tra trùng và mã đề nghị nếu đã có. Lưu căn cứ vì trạng thái màn hình lúc 09:30 đã hết hiệu lực.

- **Cho trước** hai màn hình mở lúc 09:30 và lịch hẹn hợp lệ được duyệt 09:31, **khi** gửi 09:32, **thì** cả hai đều nhận kết quả chưa đủ điều kiện, không tạo đề nghị và tra được lịch hẹn gây chặn.
- **Cho trước** nhánh độc lập không có lịch hẹn và các cổng đều đạt, **khi** hai người gửi đồng thời cho `K-904` cùng phạm vi, **thì** chỉ một đề nghị có hiệu lực; người còn lại được dẫn tới đề nghị đó, không phát sinh tác động nghiệp vụ trùng. Nhánh này không cộng dồn với nhánh hẹn lại.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Đề nghị là hồ sơ xin xem xét, duyệt là quyết định của người có quyền, còn hoàn tất cần bằng chứng đích hoàn đã nhận hàng. Gộp lại sẽ tạo cảm giác đã chuyển trách nhiệm hoặc nhận hàng dù chưa có bàn giao thực tế.
2. Cần biết kiện nào đã giao/chưa giao, POD và COD từng phần, dịch vụ có cho tách giao/hoàn hay không và hệ thống có nhận diện được phạm vi đó không. Nếu không cho tách, phải xử lý ngoại lệ theo quyền, không đổi toàn vận đơn thành chưa giao.
3. Không. Có thể nguồn truyền lại cùng kết quả bằng mã sự kiện mới; phải đối chiếu mã lần giao, nội dung và điều chỉnh. Nội dung mâu thuẫn cần xác minh, không vừa đếm hai lần vừa lấy bản mới nhất.
4. Không. Chỉ được dùng cơ chế hết hạn đã có trong chính sách/thỏa thuận và có bằng chứng thông báo; vẫn phải đạt các cổng khác như số lần giao, không hẹn lại, kiểm soát được hàng và đúng quyền.
5. Thời điểm máy chủ nhận phản ánh đồng bộ, còn đồng hồ thiết bị cũng có thể sai. Cần đối chiếu bằng chứng, mã lần giao, chuỗi bàn giao và nguồn dữ liệu để không hạ trạng thái giao thành công bởi một thất bại cũ.
6. Khi chênh lệch khiến chưa xác định được đã giao hay chưa, phần hàng bị ảnh hưởng hoặc nghĩa vụ tiền của chính phần đó. Khi đó căn cứ xét hoàn chưa đáng tin; chỉ cho xử lý song song nếu đã xác định độc lập phần chưa giao và chính sách cho phép, vẫn giữ hồ sơ chênh lệch.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Mỗi đề nghị xác định đúng đơn, kiện, vận đơn và phạm vi chưa giao; phần đã giao không bị đổi trạng thái.
- [ ] Bảng quy tắc ghi rõ chính sách, phiên bản, nhánh lý do, cách tính ngày vận hành và hạn phản hồi.
- [ ] Bộ đếm dựa trên mã lần giao hợp lệ; gửi lại cùng mã sự kiện hoặc mã mới cùng lần không làm tăng số lần.
- [ ] Kết quả đánh giá phân biệt chưa đủ điều kiện với chờ xác minh, có việc tiếp theo và người/nhóm xử lý.
- [ ] Căn cứ từ chối, liên hệ, hẹn lại và đích hoàn có nguồn xác minh; không dùng im lặng làm đồng ý ngoài chính sách.
- [ ] Thử POD đến muộn và thất bại đến sai thứ tự: không tự hạ kết quả đã giao hoặc bỏ chứng cứ mâu thuẫn.
- [ ] Khi mất kết nối, có bước xác minh và thời hạn xử lý; không tự gán lý do khách từ chối vì thiếu đồng bộ.
- [ ] Vị trí và trách nhiệm giữ hàng dựa trên bàn giao hợp lệ; quét mã hoặc duyệt đề nghị không tự tạo nhập kho.
- [ ] COD phải thu, đã thu, đã nộp được đối chiếu riêng; chênh lệch không bị xóa hoặc chuyển sang kiện khác.
- [ ] Gửi và duyệt đều kiểm tra lại dữ kiện hiện tại; hai người gửi đồng thời chỉ tạo một đề nghị đang hiệu lực cùng phạm vi.
- [ ] Quyền lập/duyệt/hủy được kiểm tra; điều chỉnh giữ nguồn gốc, lý do và lịch sử, không xóa dấu vết.
- [ ] Kiểm thử giao một phần, thiếu bằng chứng và hàng không tìm thấy có kết quả rõ ràng; quyền xem POD/thông tin liên hệ chỉ cấp cho vai trò cần thiết.

## Kết luận

Điều kiện đề nghị chuyển hoàn phải trả lời được năm câu hỏi: **hoàn phần hàng nào, vì sao không thể giao, nghĩa vụ giao/xác minh đã hoàn thành chưa, hàng và tiền đang ở đâu, ai có quyền quyết định?** Nhật ký quét mã cho biết các bước vận hành, POD giúp xác minh kết quả giao, bảng kê COD giúp kiểm tra nghĩa vụ tiền. Khi các nguồn này mâu thuẫn, cần xác minh thay vì cưỡng ép một trạng thái chung. Một đề nghị tốt không chỉ đúng ngưỡng chính sách mà còn bảo toàn được sự thật về hàng hóa, chứng từ và trách nhiệm qua từng lần bàn giao.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu mô hình sự kiện và đối chiếu cách một đơn vị công bố chính sách không giao được; không biến chính sách nước ngoài thành ngưỡng chung cho dịch vụ tại Việt Nam. Ngưỡng, quyền, phí và thời hạn trong ví dụ của bài là giả định học tập, phải thay bằng chính sách/hợp đồng đang hiệu lực khi triển khai.

1. [USPS — Domestic Mail Manual, 507 Mailer Services](https://pe.usps.com/text/DMM300/507.htm): Tra cứu mục 1.4 về hàng không phát được theo địa chỉ, lý do không phát và hướng xử lý phụ thuộc loại dịch vụ/chỉ dẫn; dùng để phân biệt lý do thất bại với quyết định hoàn.
2. [FedEx — I wasn't home when FedEx tried to deliver my package. How can I request a redelivery?](https://www.fedex.com/en-tw/customer-support/faq/receiving/delivery-options-fedex/not-home-request-redelivery.html): Tham khảo các lựa chọn sau lần giao không thành công như giao lại, điểm nhận hàng hoặc liên hệ để nhận chỉ dẫn; đối chiếu vì sao không nên mặc định một thất bại là hoàn ngay.
3. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): Tra cứu mô hình sự kiện, `eventTime`, `recordTime` và nhận diện sự kiện để thiết kế truy vết khi đồng bộ muộn; chuẩn sự kiện không tự quy định điều kiện đủ để chuyển hoàn.
