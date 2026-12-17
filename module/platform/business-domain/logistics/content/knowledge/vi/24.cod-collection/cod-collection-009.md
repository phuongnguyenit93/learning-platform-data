# Hủy giao hoặc trả hàng sau khi đã thu tiền và xác định hướng xử lý tiền

> **Trọng tâm bài học:** Tách yêu cầu hủy giao hoặc trả hàng khỏi giao dịch COD đã thực thu, rồi xác định đúng phạm vi hàng và nghĩa vụ tiền còn phải xử lý. **Nguyên tắc cốt lõi:** Không xóa khoản thu để khớp trạng thái hàng; chỉ chi hoàn theo quyết định có thẩm quyền, bằng chứng và phần nghĩa vụ chưa chi và chưa giữ chỗ.

## Mục tiêu học tập

- Phân biệt hủy lần giao, trả hàng, điều chỉnh bản ghi thu sai và hoàn tiền thực tế trên cùng vận đơn.
- Thiết kế liên kết giữa dòng hàng, kiện, lần giao, giao dịch thu, bảng kê COD và nghĩa vụ hoàn để không mất trách nhiệm qua bàn giao.
- Tính số được hoàn, số đang xử lý và phần có thể lập lệnh mới; tách nguồn chi khỏi khoản phải thu hồi người bán.
- Xử lý giao một phần, quét trùng, sự kiện sai thứ tự và kết quả chi chưa rõ mà không tạo thêm khoản thu hoặc hoàn.
- Viết tiêu chí nghiệm thu cho đóng luồng hàng, hoàn tiền và quyết toán; phát hiện lệch COD mà không bù trừ tùy tiện.

Trong vận hành logistics, hủy một lần giao, nhận lại kiện hàng và hoàn tiền cho người mua là ba việc khác nhau. Một yêu cầu hủy có thể dừng việc bàn giao hàng nhưng không làm biến mất khoản COD đã thu. Ngược lại, một kiện đã về kho cũng chưa đủ để kết luận người mua phải nhận lại toàn bộ COD: cần biết hàng nào được chấp nhận trả, khoản nào nằm trong COD và quyết định xử lý tiền đã được ai phê duyệt.

Bài học tập trung vào cách BA mô tả luồng nghiệp vụ từ bằng chứng thu tiền, yêu cầu hủy hoặc trả hàng, tiếp nhận hàng hoàn đến hoàn tiền và đối soát người bán. Mục tiêu là giúp kho, giao nhận, chăm sóc khách hàng và đối soát cùng trả lời được: **hàng đang do ai giữ, tiền đang do ai giữ, ai có nghĩa vụ trả cho ai và sự kiện nào cho phép bước tiếp theo**.

Các số tiền và chính sách trong ví dụ là giả định học tập, không phải chính sách mặc định của mọi đơn vị vận chuyển. Hàng hóa trong bài là hàng thông thường, giao dịch hợp lệ, có thẩm quyền xử lý và ghi nhận minh bạch. Các yêu cầu bắt buộc theo hợp đồng hoặc quy định áp dụng cần được xác nhận riêng, không suy ra từ quy trình minh họa.

## 1. Xác định đúng đối tượng trước khi nói “hủy”

| Đối tượng | Ý nghĩa trong bài | Điều cần tránh |
|---|---|---|
| Đơn hàng | Thỏa thuận thương mại về hàng, giá và các điều kiện với người mua | Coi một trạng thái hủy đơn là bằng chứng tiền chưa được thu |
| Kiện hàng | Đơn vị vật lý được đóng gói, lưu kho và bàn giao | Coi trả một kiện là đã trả mọi sản phẩm của đơn |
| Vận đơn | Hồ sơ vận chuyển liên kết kiện, hành trình, bên giao nhận và yêu cầu COD | Coi mã vận đơn là mã duy nhất cho mọi giao dịch thu hoặc hoàn |
| Lần giao | Một lần nhân viên thực hiện giao nhận theo lịch sử tác nghiệp | Ghi đè kết quả của lần giao cũ khi phát sinh lần giao mới |
| Giao dịch thu COD | Một lần thực sự nhận tiền, có số tiền, người thu và bằng chứng | Xóa giao dịch thu vì lần giao về sau bị đánh dấu thất bại |
| Hồ sơ trả hàng | Phạm vi hàng xin trả, hàng nhận lại, kiểm tra và quyết định xử lý | Dùng mỗi mã kiện hoàn để quyết định giá trị hoàn tiền |
| Hồ sơ hoàn tiền | Nghĩa vụ hoàn, phê duyệt, lệnh chi và kết quả trả tiền | Đồng nhất “được duyệt hoàn” với “đã nhận được tiền” |

Một đơn có thể chia thành nhiều kiện; một vận đơn có thể liên quan nhiều kiện theo mô hình của đơn vị; một kiện có thể trải qua nhiều lần giao. BA phải xác nhận quan hệ thực tế này thay vì mặc định một đơn bằng một kiện bằng một lần thu. Nếu hệ thống chỉ quản lý COD ở cấp vận đơn, việc trả một phần sản phẩm phải có bảng phân bổ đã được xác nhận, không tự chia COD theo số kiện hoặc khối lượng.

### Bốn cách hiểu cần tách riêng

- **Hủy lần giao:** dừng một lần tác nghiệp, có thể để hẹn lại hoặc chuyển sang hoàn hàng. Không tự hủy đơn thương mại.
- **Hủy phần hàng chưa bàn giao:** dừng giao phần còn lại. Phải xác định số lượng đã giao, chưa giao và khoản tiền thực tế đã nhận.
- **Trả hàng sau bàn giao:** phát sinh một luồng hàng ngược; việc chấp nhận trả và giá trị tiền hoàn cần quyết định riêng.
- **Điều chỉnh ghi nhận sai:** sửa một bản ghi thu nhầm hoặc quét giao nhầm. Đây không phải việc chi tiền nếu chưa hề có tiền thực nhận.

Ví dụ, nhân viên đã nhận 900.000 đồng nhưng chưa bàn giao hàng; sau đó người mua yêu cầu dừng giao. Kết quả hợp lệ không thể chỉ là “giao thất bại, COD = 0”. Hồ sơ phải giữ khoản thu 900.000 đồng và thể hiện hướng xử lý tiếp theo. Nếu thực tế chưa nhận tiền mà nhân viên bấm nhầm “đã thu”, cần xác minh và điều chỉnh bản ghi có dấu vết, không tạo khoản hoàn 900.000 đồng không có cơ sở.

## 2. Ba lớp thông tin không được trộn vào nhau

### 2.1. Sự thật đã xảy ra

Đây là các sự kiện có bằng chứng: nhân viên nhận tiền, bàn giao tiền tại bưu cục, hàng được giao cho người mua, hàng hoàn được kho tiếp nhận, ngân hàng xác nhận chi tiền thành công. Chúng cần có thời điểm nghiệp vụ và chủ thể thực hiện.

Một yêu cầu từ tổng đài không tự chứng minh rằng hàng đã quay về kho. Một mã quét “đã hoàn” không tự chứng minh rằng tiền đã vào tài khoản người mua.

### 2.2. Quyết định và nghĩa vụ

Đây là kết luận có thẩm quyền: chấp nhận trả một sản phẩm; duyệt hoàn 300.000 đồng; xác định người bán cần hoàn lại khoản đã nhận; xác định bên vận chuyển chịu một khoản bồi hoàn theo kết luận riêng. Quyết định phải chỉ rõ phạm vi, số tiền, căn cứ và người duyệt.

Không suy ra trách nhiệm tài chính chỉ từ việc một người đang giữ kiện hoặc đang đứng tên ca giao. Người giữ tài sản và bên chịu nghĩa vụ cuối cùng có thể khác nhau.

### 2.3. Việc thực thi còn chờ

Ví dụ: đã duyệt hoàn nhưng chưa xác nhận người nhận; đã gửi lệnh chuyển khoản nhưng chưa biết kết quả; đã yêu cầu người bán chuyển trả nhưng chưa nhận được tiền. Các trạng thái chờ này phải nhìn thấy được, có người phụ trách và hạn xử lý, thay vì bị gộp thành “đã xử lý”.

> Quy tắc nền: giữ nguyên sự thật thu tiền, ghi rõ quyết định xử lý, rồi theo dõi việc thực hiện quyết định. Không sửa quá khứ để làm cho báo cáo hiện tại có vẻ khớp.

## 3. Hồ sơ tối thiểu để quyết định hướng tiền

BA nên yêu cầu một hồ sơ liên kết được hàng, tiền và bằng chứng qua từng lần bàn giao.

| Nhóm dữ liệu | Trường hoặc bằng chứng cần có | Dùng để quyết định |
|---|---|---|
| Phạm vi giao dịch | Mã đơn, vận đơn, từng kiện, từng lần giao, dòng hàng và số lượng liên quan | Đang hủy hoặc trả phần nào; tránh dùng nhầm phạm vi |
| Thu tiền | Mã giao dịch thu, số tiền, đơn vị tiền tệ, phương thức, người thu, thời điểm thực thu, biên nhận | Có thực thu hay chỉ ghi nhầm; thu bao nhiêu |
| Giữ và bàn giao tiền | Người hoặc bộ phận giữ tiền, bảng kê COD, biên bản giao nhận tiền, xác nhận nộp ngân hàng | Tiền còn ở nhân viên, bưu cục, đang nộp hay đã vào tài khoản |
| Kết quả giao | Nhật ký quét mã, bằng chứng giao hàng, người nhận, số lượng bàn giao, lý do ngoại lệ | Hàng chưa bàn giao, giao một phần hay đã giao đủ |
| Yêu cầu hủy hoặc trả | Người yêu cầu, kênh tiếp nhận, thời điểm, lý do, phạm vi và mã hồ sơ | Ai yêu cầu điều gì; yêu cầu có bị lặp không |
| Hàng hoàn | Mã chuyến hoặc kiện hoàn, biên bản bàn giao, số lượng thực nhận, tình trạng và chênh lệch | Đủ điều kiện theo chính sách đã chốt hay còn tranh chấp |
| Quyết định tiền | Phiên bản chính sách, khoản được hoàn, khoản không hoàn, căn cứ, người duyệt | Phải trả bao nhiêu và bên nào có nghĩa vụ |
| Chi tiền | Mã nghĩa vụ hoàn, mã lệnh chi, kênh chi, người nhận đã xác minh, trạng thái và xác nhận kết quả | Đã hoàn thật hay còn chờ; ngăn chi trùng |
| Quyết toán người bán | Số đã chuyển, phần đang chặn chi, khoản phải thu hồi và số đã thu hồi | Có thể giảm khoản sắp chi hay phải thu tiền về |

Không đưa toàn bộ dữ liệu cá nhân lên màn hình kho nếu không cần. Nhân viên kho cần mã hồ sơ, phạm vi hàng và bằng chứng bàn giao; bộ phận chi tiền chỉ truy cập thông tin người nhận cần thiết, theo quyền được giao. Không thay tài khoản hoàn chỉ vì có tin nhắn yêu cầu, thiếu bước xác minh theo quy trình.

## 4. Tách trạng thái hàng, thu tiền, hoàn tiền và quyết toán

Một trạng thái duy nhất như “đã hủy” không mô tả đủ nghiệp vụ. Có thể cần bốn trục độc lập:

| Trục | Một số trạng thái nghiệp vụ minh họa |
|---|---|
| Hàng hóa | Chưa bàn giao; đã bàn giao một phần; đã bàn giao đủ; đang nhận lại; đang trung chuyển hoàn; kho đã nhận; đang xử lý chênh lệch |
| Thu và bàn giao COD | Chưa xác nhận thu; đã xác nhận thu; đang chờ bàn giao; bưu cục đã nhận; đang nộp ngân hàng; tài khoản đã nhận; đang lệch quỹ |
| Hoàn tiền | Chưa có yêu cầu; đang xác minh; chờ quyết định; đã duyệt; chờ nguồn chi; đang chuyển; chưa rõ kết quả; đã hoàn thành; bị từ chối có lý do |
| Quyết toán người bán | Chưa đến kỳ; chặn chi một phần; đủ điều kiện chi; đã chi; phát sinh phải thu hồi; đã thu hồi một phần hoặc đủ |

“Đã xác nhận thu” là một sự kiện không bị xóa khi tiền được nộp lên bưu cục. Các bước bàn giao tiếp theo đổi người giữ tiền chứ không tạo thêm doanh thu COD hay thêm một lần thu từ người mua.

### Quy tắc chuyển trạng thái minh họa

1. Chỉ xác nhận thực thu khi có bằng chứng theo phương thức thu đã được chấp nhận. Ảnh chụp màn hình chuyển khoản đơn lẻ không thay thế kết quả đối soát nếu quy trình yêu cầu xác nhận từ bên nhận tiền.
2. Yêu cầu hủy hoặc trả chỉ mở hồ sơ và kiểm soát khoản có nguy cơ chi sai. Nó không trực tiếp tạo kết quả hoàn thành hoàn tiền.
3. Kho quét nhận kiện hoàn cập nhật luồng hàng. Quyết định hoàn tiền còn dựa vào phạm vi hàng, số tiền và chính sách áp dụng.
4. Chỉ lập lệnh chi cho nghĩa vụ đã duyệt, đúng người nhận, đủ nguồn chi được phép và không có lệnh đang xử lý cho cùng phần tiền.
5. “Đã hoàn thành” phải dựa trên kết quả chi có thể đối soát. Mất kết nối sau khi gửi lệnh là “chưa rõ kết quả”, không phải “thất bại chắc chắn”.
6. Sự kiện đến muộn bổ sung lịch sử và có thể mở ngoại lệ; không tự đưa trạng thái đã kiểm chứng về trạng thái cũ.
7. Sự kiện hoặc quyết định bị sửa phải có bản điều chỉnh, lý do và người duyệt. Không xóa dấu vết thu, bàn giao hoặc chi tiền đã thực hiện.

Trình tự “kho nhận hàng rồi mới hoàn tiền” chỉ là một chính sách có thể chọn. Có mô hình cho phép hoàn sớm theo bằng chứng bàn giao hàng trả cho đơn vị vận chuyển. BA phải nêu rõ điểm kích hoạt, ngoại lệ, hạn mức và bên gánh rủi ro đã được phê duyệt; không tự áp dụng một trình tự cho mọi loại hợp đồng.

### Sơ đồ kiểm soát hướng tiền sau yêu cầu hủy hoặc trả

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu và xác định phạm vi"] --> B{"Đã xác minh thực thu?"}
    B -->|Chưa đủ bằng chứng| C["Xác minh thu và người giữ tiền"]
    C --> B
    B -->|Xác nhận chưa thu| D["Điều chỉnh bản ghi sai theo quyền nếu có"]
    B -->|Đã thực thu| E["Xác minh hàng giao và hàng nhận lại"]
    E --> F{"Đủ căn cứ duyệt tiền?"}
    F -->|Chưa| G["Mở ngoại lệ có chủ xử lý và hạn phản hồi"]
    G --> E
    F -->|Đủ| H["Duyệt nghĩa vụ và xác định nguồn chi"]
    H --> I["Kiểm tra phần chưa chi và giữ chỗ cho lệnh"]
    I --> J{"Kết quả chi đã xác nhận?"}
    J -->|Chưa rõ| K["Giữ chỗ và tra soát lệnh cũ"]
    K --> J
    J -->|Thất bại và không chi| L["Giải tỏa giữ chỗ theo bằng chứng"]
    L --> I
    J -->|Thành công| M["Đối soát hoàn tiền và quyết toán người bán"]
    M --> N["Đóng từng luồng khi đủ bằng chứng"]
```

Sơ đồ không buộc mọi hồ sơ phải đợi kho nhận hàng: điều kiện tại bước duyệt tuân theo chính sách đã chốt. Nhánh chưa thực thu chỉ được dùng sau xác minh, không dùng việc thiếu bản ghi do mất mạng làm bằng chứng không có tiền. Lệnh chỉ được giữ chỗ khi đủ quyền, nguồn và số còn được phép; kết quả thành công đưa khoản đó từ đang xử lý sang đã chi, không tính ở cả hai nhóm.

## 5. Bảng quyết định hướng xử lý tiền

Các nhánh dưới đây dùng giả định việc hủy hoặc trả đã nằm trong phạm vi được tiếp nhận. Điều kiện duyệt và thời hạn cụ thể vẫn cần chốt với các bên có trách nhiệm.

| Tình huống đã xác minh | Hướng xử lý nghiệp vụ | Kiểm soát bắt buộc |
|---|---|---|
| Ghi “đã thu” nhưng thực tế chưa nhận tiền | Xác minh và điều chỉnh bản ghi sai, không chi hoàn | Bằng chứng tiền chưa phát sinh; lịch sử trước và sau điều chỉnh |
| Đã thu, chưa bàn giao hàng, chấp nhận hủy toàn bộ | Dừng giao, thu hồi hàng về điểm kiểm soát, xác định và thực hiện khoản phải hoàn | Xác nhận không có phần hàng đã giao; không trả tiền hai lần tại hiện trường và tại văn phòng |
| Đã thu, đã giao, hồ sơ trả đang chờ kiểm tra | Mở luồng hàng hoàn và theo dõi quyết định tiền; chặn phần quyết toán có căn cứ theo chính sách | Không coi yêu cầu trả là đã đủ điều kiện chi; có hạn xử lý và cơ chế khiếu nại |
| Chấp nhận trả toàn bộ, tiền chưa chi cho người bán | Chặn khoản sắp chi thuộc phạm vi trả; lập nghĩa vụ hoàn được duyệt | Kiểm tra quyền giữ hoặc điều chỉnh khoản chi theo thỏa thuận |
| Chấp nhận trả một phần, tiền chưa chi cho người bán | Hoàn phần được duyệt; chỉ giải tỏa phần còn lại khi đủ điều kiện | Phân bổ theo dòng hàng và cấu phần tiền, không chia đều tùy ý |
| Chấp nhận trả, tiền đã chi cho người bán | Ghi khoản cần người bán trả lại hoặc dùng nguồn ứng được phê duyệt để hoàn; theo dõi riêng | Không ghi giảm khoản đã chi như thể tiền tự quay về; không coi nguồn ứng là khoản đã thu hồi |
| Đã gửi tiền hoàn nhưng kết quả chưa rõ | Tra soát lệnh cũ; giữ phần tiền đang xử lý | Không lập lệnh mới chỉ vì người mua chưa nhìn thấy tiền |
| Hàng nhận lại khác số lượng hoặc tình trạng được duyệt | Mở chênh lệch, quyết định phần không tranh chấp và phần cần xác minh theo chính sách | Không mặc định người mua hay nhân viên phải chịu; lưu đủ các bàn giao |
| Tiền thực nhận khác số khai báo | Đối chiếu bảng kê, biên nhận, giao dịch và người giữ tiền; tách hồ sơ lệch tiền | Không sửa giá trị hàng trả để che chênh lệch COD |

Một khoản có thể đang chờ xác minh nhưng không được “treo vô thời hạn” vì thiếu người chịu trách nhiệm. Yêu cầu nghiệp vụ phải quy định người xử lý, hạn phản hồi, cách nâng cấp hồ sơ và cách xử lý phần đã rõ. Nếu nguồn tiền chưa sẵn sàng, hồ sơ phải thể hiện đúng nghĩa vụ và trở ngại, không báo người mua là đã hoàn.

## 6. Cách xác định số phải hoàn và số còn được quyết toán

### 6.1. Phân rã COD trước khi tính

COD có thể bao gồm giá hàng và các khoản thu khác đã được thỏa thuận. Cần tách tối thiểu:

- Giá trị hàng theo dòng hàng, số lượng và phân bổ giảm giá.
- Phí vận chuyển, phụ phí hoặc khoản thu khác, nếu có trong COD.
- Bên hưởng từng cấu phần và điều kiện hoàn của cấu phần đó.
- Khoản thu thừa, thu thiếu hoặc khoản cần điều chỉnh đã xác minh.

Không mặc định phí luôn được hoàn hoặc luôn bị giữ lại. Không tự trừ phí hoàn hàng vào tiền trả người mua nếu chưa có căn cứ và thẩm quyền. Chính sách phải chỉ rõ cách xử lý khuyến mại theo ngưỡng, làm tròn, trả nhiều đợt và phân bổ khi đơn được tách kiện.

### 6.2. Tách nghĩa vụ khỏi khả năng có tiền ngay

Với một hồ sơ cụ thể, có thể định nghĩa:

```text
A = Tổng nghĩa vụ hoàn đang có hiệu lực, đã được duyệt cho phạm vi đó
D = Tổng tiền đã chi hoàn thành công cho cùng nghĩa vụ
P = Tổng tiền đã giữ chỗ cho lệnh đang xử lý hoặc chưa rõ kết quả
N = Phần còn có thể lập lệnh mới = A - D - P
```

Nếu `N < 0`, phải chặn và đưa ra ngoại lệ vượt nghĩa vụ hoặc trùng phạm vi; không che lỗi bằng cách hiển thị về 0. Lệnh đã xác nhận thất bại và đã được giải tỏa giữ chỗ không nằm trong `P`. Việc giải tỏa cần kết quả tra soát, không chỉ dựa vào hết thời gian chờ trên màn hình.

`N` không phải số dư tiền mặt của nhân viên hay số dư tài khoản ngân hàng. Trước khi chi vẫn phải xác minh nguồn tiền, thẩm quyền và hạn mức. Một công ty có thể có tiền trong tài khoản nhưng phần đó thuộc các hồ sơ khác, không phải nguồn được phép sử dụng tùy ý.

Các ràng buộc bổ sung:

- Tổng phạm vi hàng được hoàn qua nhiều hồ sơ không vượt quá phạm vi đủ điều kiện của giao dịch gốc, trừ khoản bổ sung được phê duyệt và phân loại riêng.
- Tổng hoàn gắn với COD thực thu không vượt phần có căn cứ để hoàn từ giao dịch đó. Bồi hoàn hoặc hỗ trợ ngoài COD phải có hồ sơ, nguồn và phê duyệt riêng, không giả thành khoản thu cũ.
- Phần còn phải trả người bán được tính từ quyền hưởng đã xác định, các khoản điều chỉnh có căn cứ và số đã trả; không đơn giản lấy COD trừ tiền hoàn trong mọi mô hình.
- Khoản người bán phải trả lại và khoản đã thực trả lại là hai số khác nhau. Khi chưa thu hồi được, còn một khoản phải thu, không phải tiền sẵn có.

### 6.3. Ví dụ nhất quán, không có phí trong COD

Giả định đơn có ba sản phẩm cùng giá 300.000 đồng, COD 900.000 đồng; không có phí hoặc giảm giá trong COD. Người mua đã trả đủ và nhận đủ. Sau đó trả một sản phẩm, được chấp nhận hoàn 300.000 đồng.

**Nhánh A: chưa quyết toán người bán.** Chặn 300.000 đồng thuộc phần trả; hoàn người mua 300.000 đồng; sau các điều kiện quyết toán còn lại, chi người bán 600.000 đồng. Kiểm tra cho trường hợp đơn giản này: 300.000 + 600.000 = 900.000 đồng.

**Nhánh B: đã trả người bán 900.000 đồng.** Quyết định trả hàng làm phát sinh khoản người bán phải hoàn lại 300.000 đồng theo thỏa thuận của ví dụ. Nếu nhận đủ 300.000 đồng từ người bán rồi hoàn người mua, người bán còn hưởng ròng 600.000 đồng. Lưu riêng ba giao dịch thực tế: đã chi người bán 900.000; đã nhận lại 300.000; đã hoàn người mua 300.000. Không sửa giao dịch 900.000 thành 600.000.

Nếu được phép ứng 300.000 đồng trước khi thu hồi từ người bán, phải ghi rõ nguồn ứng và khoản phải thu chưa tất toán. Người mua nhận được tiền không có nghĩa khoản phải thu người bán đã đóng. Đây là hai tiêu chí hoàn thành khác nhau.

## 7. Luồng nghiệp vụ từ yêu cầu đến đóng hồ sơ

### Bước 1: Tiếp nhận và khóa đúng phạm vi cần kiểm soát

Chăm sóc khách hàng ghi nhận yêu cầu, kiểm tra người yêu cầu, liên kết mã giao dịch và phạm vi hàng. Nếu đã có hồ sơ cho cùng phần hàng, bổ sung thông tin vào hồ sơ hiện hữu hoặc xử lý xung đột, không tạo hai nghĩa vụ độc lập.

Hệ thống kiểm tra trạng thái thực tế. Nếu yêu cầu hủy đến sau khi có bằng chứng giao, chuyển sang nhánh trả hàng hoặc ngoại lệ phù hợp; không tự ghi lùi thời điểm hủy để hợp thức hóa nhánh “chưa giao”. Việc chặn quyết toán phải có số tiền, lý do, thời hạn và quyền thực hiện cụ thể, không giữ toàn bộ các vận đơn không liên quan của người bán.

### Bước 2: Xác minh hàng và tiền độc lập

Điều phối xác nhận kiện ở đâu và người nhận nào đã nhận phần nào. Bộ phận đối soát xác nhận thu tiền bằng biên nhận, bảng kê và dữ liệu thanh toán. Nếu nhân viên chưa về nộp quỹ, tiền đã thu vẫn phải được theo dõi ở người đó, không đánh dấu là chưa thu.

Nếu bằng chứng xung đột, mở ngoại lệ có chủ sở hữu. Không kết luận một ảnh kiện hàng đủ để chứng minh người mua chưa trả tiền; cũng không dùng bằng chứng tiền đã thu để khẳng định đã bàn giao đủ hàng.

### Bước 3: Tổ chức luồng hàng quay về

Tạo chỉ dẫn nhận lại theo phạm vi được chấp nhận, gắn mã kiện hoặc dòng hàng và các lần bàn giao. Ở mỗi điểm nhận, lưu số lượng, tình trạng, thời điểm và người nhận trách nhiệm. Bao bì ngoài khớp mã không đồng nghĩa bên trong đủ hàng.

Nếu kho nhận 1 sản phẩm trong hồ sơ xin trả 2, ghi thực nhận 1 và thiếu 1, không sửa số xin trả để che chênh lệch. Chính sách quyết định phần có thể hoàn ngay và phần còn phải xác minh.

### Bước 4: Ra quyết định tiền có thẩm quyền

Người được phân quyền xác nhận cấu phần được hoàn, tổng nghĩa vụ, bên chịu phí hoặc khoản chênh lệch, điều kiện chi và phương thức trả. Nếu người mua được quyền hoàn trước khi hàng về kho theo chính sách cụ thể, ghi rõ bằng chứng kích hoạt thay thế.

Nếu điều chỉnh số tiền đã duyệt, dùng một phiên bản quyết định mới. Phần đã chi thành công không tự biến mất khi giảm số được duyệt; cần hồ sơ xử lý chênh lệch riêng.

### Bước 5: Xác định nguồn và thực hiện trả tiền

Đối soát xác định tiền chưa chi, khoản cần thu hồi hoặc nguồn ứng được phép. Bộ phận chi tiền kiểm tra người nhận và các lệnh đang xử lý. Nếu hoàn tiền tại hiện trường được cho phép, nhân viên phải có hạn mức, biên nhận và cơ chế ghi nhận giữ chỗ trước khi chi; khi mất kết nối không thể kiểm soát trùng, chuyển sang quy trình ngoại lệ đã được phê duyệt thay vì tự chi thêm.

Gửi lệnh không phải hoàn thành. Chỉ cập nhật thành công khi có bằng chứng kết quả từ kênh chi hoặc biên nhận tiền mặt đúng quy trình. Khoản hoàn phải có người trả, người nhận, số tiền, thời điểm và liên kết nghĩa vụ.

### Bước 6: Đối soát và giải tỏa phần không còn bị chặn

Đối chiếu ba nhóm: thu và bàn giao COD, trả hàng và quyết định hoàn, chi hoàn và quyết toán người bán. Cập nhật đúng số đã giải tỏa, số còn chặn, khoản phải thu và chênh lệch chưa xử lý.

Không đánh dấu đóng tài chính chỉ vì hàng đã về kho. Cũng không buộc luồng hàng báo “xong” để hợp thức hóa một khoản hoàn sớm hợp lệ. Các trục hoàn thành độc lập rồi mới kết luận hồ sơ tổng đã kết thúc.

## 8. Giao một phần, quét trùng và cập nhật sai thứ tự

### 8.1. Giao một phần sau khi đã thu toàn bộ

Giả định một lần giao dự kiến bàn giao ba sản phẩm và thu 900.000 đồng. Nhân viên đã nhận đủ tiền nhưng người mua chỉ nhận hai sản phẩm; sản phẩm còn lại chưa rời sự kiểm soát của nhân viên. Hệ thống phải ghi:

- Thực thu 900.000 đồng và phương thức thu.
- Thực giao hai sản phẩm; một sản phẩm chưa giao và đang do nhân viên giữ.
- Phạm vi yêu cầu hủy hoặc điều chỉnh liên quan sản phẩm chưa giao.
- Khoản cần hoàn hoặc điều chỉnh theo quyết định đã duyệt, không tự mặc định người mua còn thiếu tiền.

Nếu ba sản phẩm có giá khác nhau, không lấy một phần ba COD. Nếu dữ liệu không chỉ ra sản phẩm nào chưa giao, phải làm rõ hoặc đối chiếu trước khi tính, không suy từ khối lượng kiện hoàn.

### 8.2. Quét trùng không tạo thêm quyền hoàn

Một kiện có thể được quét hai lần ở cùng cửa kho hoặc qua hai thiết bị. Hệ thống cần nhận diện sự kiện trùng bằng mã sự kiện và ngữ cảnh tác nghiệp; quét lại chỉ bổ sung xác nhận hoặc cảnh báo, không cộng thêm số lượng hàng trả.

Mã quét kiện không thay cho mã nghĩa vụ hoàn. Hai lần quét một kiện, hai yêu cầu qua tổng đài và ứng dụng, hoặc hai người bấm xác nhận không được tạo hai khoản hoàn cho một phạm vi. Ngược lại, không được gộp hai giao dịch thu thực sự chỉ vì cùng mã vận đơn: nếu thực thu hai lần, đó có thể là thu trùng cần xác minh và hoàn khoản thu thừa có căn cứ.

### 8.3. Cập nhật sai thứ tự

Nhân viên thu tiền lúc 10:05 nhưng thiết bị mất mạng. Tổng đài tiếp nhận hủy lúc 10:10; sự kiện thu được tải lên lúc 10:40. Đây là một tình huống minh họa về thứ tự sự kiện, không phải ba giao dịch mới.

Cần lưu cả thời điểm thực hiện và thời điểm hệ thống nhận. Khi sự kiện thu đến muộn, hồ sơ hủy phải chuyển sang kiểm tra nhánh “đã thu”, không giữ kết luận “không phát sinh tiền” chỉ vì trước đó chưa nhìn thấy bản ghi. Bằng chứng thời gian từ thiết bị cần được đánh giá cùng biên nhận và bàn giao, không mặc nhiên tin mọi đồng hồ thiết bị.

Tương tự, một sự kiện “giao thành công” của lần giao trước đến sau khi kiện đã được nhận hoàn không được tự đặt hàng trở lại trạng thái đang ở người mua. Phải liên kết đúng lần giao, giữ lịch sử và mở xung đột nếu bằng chứng không thể đồng thời đúng.

### 8.4. Mất mạng khi hoàn tiền

Nếu bộ phận chi gửi lệnh 300.000 đồng rồi mất kết nối, giao diện không được đề nghị thử lại bằng một lệnh hoàn mới mà không kiểm tra. Phần 300.000 đồng phải tiếp tục nằm trong số đang xử lý. Sau khi tra soát:

- Thành công: ghi nhận đã hoàn, không phát lệnh mới.
- Thất bại được xác nhận, không phát sinh chi: giải tỏa giữ chỗ và cho phép thử lại theo quyền.
- Chưa rõ: tiếp tục tra soát với hạn xử lý và người chịu trách nhiệm; không báo thành công, không tự coi là thất bại.

Yêu cầu công nghệ ở đây phục vụ mục tiêu vận hành: người mua không bị chi hai lần, nhân viên không phải đoán kết quả và đối soát truy được một nghĩa vụ qua nhiều lần thử.

## 9. Lệch COD phải đi vào hồ sơ riêng, không sửa tiền hoàn để bù

Giả định nhân viên khai thực thu 900.000 đồng nhưng bưu cục chỉ nhận bàn giao 850.000 đồng. Người mua được chấp nhận hoàn 300.000 đồng cho một sản phẩm.

Hai vấn đề cần được quản lý riêng:

1. Nghĩa vụ hoàn người mua 300.000 đồng có căn cứ theo quyết định trả hàng.
2. Chênh lệch bàn giao 50.000 đồng cần xác minh bằng biên nhận thu, bảng kê COD, biên bản bàn giao và dữ liệu nộp tiền.

Không giảm tiền hoàn còn 250.000 đồng để “đủ quỹ”. Không tăng giá trị hàng giữ lại hoặc sửa số đã thu thành 850.000 đồng khi bằng chứng người mua đã trả 900.000 đồng. Nếu nguồn chi thiếu, báo đúng việc chờ nguồn hoặc sử dụng nguồn được phê duyệt, đồng thời theo dõi nghĩa vụ chưa thực hiện và thời hạn liên quan.

Kết luận trách nhiệm chênh lệch phải có căn cứ và thẩm quyền. Số dư thiếu tại một điểm bàn giao chưa tự chứng minh cá nhân cụ thể gây thất thoát; cần kiểm tra cả lỗi ghi nhận, gán nhầm bảng kê, tiền đang nộp và giao dịch đến muộn. Khoản thu hồi hoặc bồi hoàn sau kết luận phải được ghi riêng, không xóa chênh lệch ban đầu.

## 10. Phân vai và bằng chứng đóng hồ sơ

| Vai trò | Trách nhiệm chính | Không tự quyết thay vai trò khác |
|---|---|---|
| Nhân viên giao nhận | Ghi đúng hàng giao, tiền thực thu, hàng nhận lại và các bàn giao | Không tự xóa tiền thu hoặc hoàn ngoài quyền được giao |
| Kho hoặc bưu cục | Xác nhận thực nhận hàng, tình trạng và nhận bàn giao tiền theo chức năng | Không coi quét hàng hoàn là duyệt tiền hoàn |
| Chăm sóc khách hàng | Tiếp nhận, xác minh yêu cầu, theo dõi cam kết và thông báo đúng trạng thái | Không báo đã hoàn chỉ vì đã chuyển yêu cầu cho kế toán |
| Bộ phận có thẩm quyền về trả hàng | Xác định phạm vi được chấp nhận và căn cứ thương mại | Không sửa bằng chứng thực giao hoặc thực nhận |
| Đối soát COD | Kiểm tra thu, bàn giao, phân bổ, chặn hoặc giải tỏa quyết toán theo quyền | Không tự sử dụng tiền hồ sơ khác để bù thiếu |
| Người duyệt và người chi tiền | Kiểm tra nghĩa vụ, người nhận, nguồn chi, hạn mức và kết quả | Không tự duyệt và thực hiện ngoài cơ chế phân quyền được chấp nhận |

Tùy quy mô, một người có thể đảm nhận nhiều vai trò, nhưng quy tắc phân quyền, hạn mức và kiểm tra độc lập phải được nêu rõ. Không mặc định bắt buộc thêm một cấp duyệt cho mọi khoản nhỏ, cũng không bỏ qua kiểm soát đối với khoản có rủi ro cao.

### Tiêu chí đóng theo từng phần

- **Đóng luồng hàng:** số lượng và tình trạng đã được xác nhận tại điểm kết thúc, mọi chênh lệch có kết luận hoặc hồ sơ tiếp nhận trách nhiệm rõ ràng.
- **Hoàn tiền người mua hoàn tất:** số phải hoàn theo quyết định có hiệu lực đã được chi thành công, hoặc đã có kết luận hợp lệ không phát sinh nghĩa vụ; không còn khoản chi chưa rõ kết quả.
- **Đối soát người bán hoàn tất:** phần giữ lại, phần đã chi, phần cần thu hồi và phần đã thu hồi được đối chiếu; khoản phải thu chưa thu không bị coi là tiền đã về.
- **Đóng hồ sơ tổng:** các luồng liên quan đều đạt điều kiện; nếu chuyển một nghĩa vụ sang hồ sơ khác, phải có mã liên kết, số dư và người tiếp nhận, không dùng việc chuyển hồ sơ để làm biến mất nghĩa vụ.

## 11. Các tiêu chí nghiệm thu có thể kiểm tra

Các tiêu chí dưới đây là ví dụ để BA chuyển thành bộ kiểm thử phù hợp chính sách đã chốt. Chúng kiểm tra hệ quả vận hành, không chỉ kiểm tra tên trạng thái.

| Mã | Với điều kiện | Khi có thao tác hoặc sự kiện | Kết quả cần quan sát |
|---|---|---|---|
| AC01 | Đã thực thu 900.000 đồng, chưa bàn giao hàng | Yêu cầu hủy được chấp nhận | Giữ nguyên giao dịch thu; mở nhánh xử lý tiền và luồng hàng, không đưa thực thu về 0 |
| AC02 | Chỉ bấm nhầm đã thu, đã xác minh không nhận tiền | Người có quyền duyệt điều chỉnh | Có lịch sử điều chỉnh và bằng chứng; không phát sinh lệnh hoàn |
| AC03 | COD 900.000 cho ba sản phẩm 300.000, nhận trả một sản phẩm được duyệt | Tính khoản hoàn | Nghĩa vụ 300.000; phạm vi còn lại 600.000 trong giả định không có phí; không hủy toàn bộ đơn |
| AC04 | Cùng một kiện trả đã được nhận kho | Thiết bị gửi lại đúng sự kiện quét | Không tăng số lượng thực nhận, không tạo nghĩa vụ hoàn thứ hai; truy được lần gửi lại |
| AC05 | Cùng phạm vi hàng đã có yêu cầu trên ứng dụng | Tổng đài mở yêu cầu khác | Hiện hồ sơ liên quan để gộp hoặc xử lý xung đột theo quyền; không cộng hai nghĩa vụ |
| AC06 | Hủy đã ghi nhận nhưng bản ghi thu offline đến muộn | Đồng bộ bằng chứng thực thu hợp lệ | Kiểm tra lại hướng xử lý tiền và thông báo ngoại lệ; không bỏ qua khoản thu |
| AC07 | Một lệnh 300.000 đang chưa rõ kết quả | Người vận hành bấm thử lại | Không tạo khoản chi độc lập vượt phần còn được phép; ưu tiên tra soát lệnh cũ |
| AC08 | Ngân hàng xác nhận lệnh cũ thành công sau thời gian chờ | Nhận kết quả và nhận lặp lại kết quả đó | Chỉ ghi một lần chi thành công; số còn phải hoàn không bị trừ hai lần |
| AC09 | Người bán đã nhận đủ 900.000; hoàn được duyệt 300.000 | Duyệt hồ sơ trả | Hiện khoản phải thu hồi hoặc nguồn ứng được duyệt; giao dịch đã chi 900.000 không bị sửa |
| AC10 | Thực thu 900.000, bàn giao 850.000, nghĩa vụ hoàn 300.000 | Đối soát cuối ca | Tách lệch 50.000; không tự giảm hoàn; báo người phụ trách và tình trạng nguồn chi |
| AC11 | Đã duyệt trả hai sản phẩm, kho thực nhận một | Kho xác nhận nhận hàng | Ghi đúng một thực nhận và một chênh lệch; quyết định tiền theo phạm vi đã được xác minh, không tự báo đủ |
| AC12 | Có hai giao dịch thu thực tế cho cùng vận đơn | Đối soát phát hiện | Không tự gộp bằng mã vận đơn; xác minh thu trùng và xử lý khoản thu thừa có căn cứ |
| AC13 | Hàng đã nhận hoàn, sự kiện giao cũ đến sau | Xử lý sự kiện đến muộn | Giữ lịch sử theo lần giao; không tự khôi phục hàng ở người mua; cảnh báo nếu bằng chứng xung đột |
| AC14 | Đã hoàn 200.000, đang chuyển 100.000 trên nghĩa vụ 300.000 | Yêu cầu lập thêm lệnh 100.000 | Bị chặn vì không còn phần có thể lập lệnh; không chờ tới cuối ngày mới phát hiện chi vượt |
| AC15 | Kho đã nhận đủ hàng nhưng tiền hoàn còn chưa rõ kết quả | Người dùng yêu cầu đóng hồ sơ tổng | Cho thấy hàng đã xong nhưng tài chính chưa xong; không báo hoàn thành tổng |

Mỗi tiêu chí cần dữ liệu đầu vào và bằng chứng đầu ra: bản ghi thu trước và sau hủy, lịch sử lần giao, biên bản kho, sổ nghĩa vụ hoàn, lệnh chi và bảng kê COD. Chỉ chụp màn hình “thành công” của ứng dụng không đủ để nghiệm thu một quy trình nhiều bên.

## 12. Những câu hỏi BA phải chốt với vận hành

- Sau thực thu, ai được chấp nhận hủy giao và ai được quyết định trả hàng? Quyền này thay đổi thế nào khi hàng đã bàn giao một phần?
- Đơn vị đang thu COD ở cấp đơn, vận đơn, kiện hay lần giao? Nếu chia kiện, khoản thu được phân bổ bằng căn cứ nào?
- Bằng chứng nào xác nhận đã thu, đã giao, đã nhận lại, đã nộp tiền và đã hoàn thành chi tiền ở từng kênh?
- Điều kiện hoàn tiền là lúc tiếp nhận yêu cầu, lúc người mua bàn giao hàng trả hay lúc kho kiểm tra xong? Ai chịu rủi ro nếu hoàn sớm?
- Phí, giảm giá và các khoản thu khác được phân bổ ra sao khi trả một phần hoặc nhiều đợt? Ai duyệt điều chỉnh?
- Khi đã chi người bán, có quyền thu hồi hoặc bù trừ ở kỳ sau không? Giới hạn, căn cứ và nguồn hoàn trước là gì?
- Nhân viên hiện trường có được hoàn tiền không? Khi mất mạng, làm sao ngăn hoàn trùng với bộ phận trung tâm?
- Ai tra soát lệnh chưa rõ kết quả, hạn phản hồi bao lâu và khi nào phải nâng cấp xử lý?
- Thông báo nào gửi người mua khi mới tiếp nhận, khi đã duyệt và khi thực sự hoàn thành? Có nói rõ khoản còn chờ không?
- Những khoản chưa xử lý được sẽ xuất hiện trên báo cáo nào, với mã hồ sơ, người phụ trách, số dư và thời gian tồn đọng nào?

## Sản phẩm mẫu: hồ sơ trả một phần từ tiếp nhận đến quyết toán

Đây là một ca học tập độc lập. Đơn **DH-M01** gồm bộ sổ X giá 400.000 đồng, bình nước Y giá 250.000 đồng và túi Z giá 350.000 đồng; COD 1.000.000 đồng, không phí và giảm giá. Cả ba nằm trong kiện K-M01, gắn vận đơn VD-M01, được giao đủ ở lần giao LG-M01. Biên nhận TH-M01 xác nhận thực thu 1.000.000 đồng; bảng kê BK-M01 cùng xác nhận nộp tiền chứng minh toàn bộ khoản thu đã vào tài khoản doanh nghiệp, chưa quyết toán người bán.

Người mua yêu cầu trả Y, không trả X và Z. Chính sách giả định đã được các bên chấp nhận: chỉ duyệt hoàn sau khi kho kiểm tra đúng Y, chặn phần tương ứng trước khi chi người bán, không có phí trả hàng trong ca này. Bộ phận có quyền được phép chi từ khoản COD chưa quyết toán, người nhận tiền đã được xác minh. Hàng trả dùng kiện KR-M01 và hồ sơ R-M01, không thay mã kiện giao gốc.

### Sản phẩm đầu ra: bảng theo dõi và bộ quy tắc đã điền

| Bước và bằng chứng | Ghi nhận hàng hoặc quyết định | Ghi nhận tiền và trách nhiệm |
|---|---|---|
| Tiếp nhận R-M01 đối chiếu TH-M01, LG-M01 | Chỉ Y được xin trả; X và Z vẫn ở người mua | Giữ nguyên thực thu 1.000.000; đối soát chặn 250.000 theo quyền, chưa gọi là đã hoàn |
| Biên bản nhận KR-M01, sự kiện kho EV-R01 | Kho nhận đúng 1 Y, kiểm tra đạt; liên kết dòng Y của DH-M01 | Người có thẩm quyền duyệt nghĩa vụ HT-M01 = 250.000; không tạo nghĩa vụ từ riêng thao tác quét |
| Thiết bị gửi lại EV-R01 | Giữ thực nhận 1 Y, truy vết lần gửi lại | Vẫn chỉ HT-M01 = 250.000, không cộng thành 500.000 |
| Chi theo lệnh LC-M01 sau kiểm tra quyền, nguồn và người nhận | Luồng hàng Y đủ bằng chứng kết thúc | Giữ chỗ 250.000; mất kết nối sau gửi nên A = 250.000, D = 0, P = 250.000, N = 0; bộ phận chi tra soát |
| Kết quả có đối soát xác nhận LC-M01 thành công | Không thay đổi lịch sử hàng | Cập nhật D = 250.000, P = 0, N = 0; nhận lại cùng kết quả không trừ thêm nghĩa vụ |
| Bảng kê quyết toán QT-M01, đủ điều kiện chi phần còn lại | X và Z giữ nguyên giao thành công, Y đã nhận hoàn | Chi người bán 750.000; đối chiếu 250.000 hoàn người mua + 750.000 chi người bán = 1.000.000 thực thu |
| Kiểm tra đóng R-M01 | Có bằng chứng nhận Y, không còn chênh lệch hàng | Có xác nhận hoàn và quyết toán; không còn lệnh chưa rõ kết quả hoặc nghĩa vụ tồn đọng |

Bộ quy tắc để bàn giao triển khai: mỗi dòng hàng trả phải dẫn về phạm vi giao gốc; phê duyệt mới tạo nghĩa vụ tiền; mỗi lần gửi lệnh phải tham chiếu nghĩa vụ và phần giữ chỗ; chỉ kết quả được xác nhận mới ghi chi thành công; quyết toán không chi phần đang chặn; mọi điều chỉnh giữ lịch sử và người chịu trách nhiệm.

### Vì sao chọn thiết kế này?

1. **Tách mã và phạm vi:** R-M01 liên kết Y, K-M01, KR-M01 và LG-M01 nên kho có thể nhận kiện trả mới mà không xóa bằng chứng giao cũ. Điều này cũng ngăn việc hoàn cả đơn khi chỉ trả một sản phẩm.
2. **Tách quyết định khỏi thực thi:** HT-M01 và LC-M01 khác nhau; gửi lệnh chưa có nghĩa người mua nhận tiền. Giữ chỗ giúp bộ phận hiện trường không chi tiền mặt thêm trong lúc trung tâm đang tra soát.
3. **Tách quyền hưởng khỏi người giữ tiền:** bảng kê và xác nhận nộp tiền xác định nguồn có thể dùng theo quyền; giá Y quyết định phần hoàn, không phải số dư tại một ca giao. Phần 750.000 chỉ được giải tỏa khi thỏa điều kiện quyết toán còn lại.

**Ngoại lệ và tiêu chí chấp nhận:** Với điều kiện LC-M01 chưa rõ kết quả, khi người mua yêu cầu nhận thêm 250.000 tiền mặt thì không phát lệnh độc lập; hiển thị người tra soát và hạn phản hồi. Với điều kiện EV-R01 đã ghi nhận, khi nhận lại sự kiện đó thì số lượng vẫn là 1. Với điều kiện Y đã nhận hoàn, khi bản tin giao cũ của LG-M01 đến muộn thì bổ sung lịch sử đúng lần giao, không chuyển Y về trạng thái đang ở người mua. Nếu LC-M01 được xác nhận thất bại không phát sinh chi, chỉ sau giải tỏa giữ chỗ theo bằng chứng mới được thử lại với liên kết HT-M01 và các kiểm tra quyền, nguồn, người nhận tương ứng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Hủy vận đơn rồi đặt COD thực thu về 0 | Trộn trạng thái hàng và tiền; khoản nhân viên đang giữ biến mất khỏi đối soát | Sai: hủy = xóa thu. Đúng: giữ giao dịch thu, mở hồ sơ hủy hoặc trả và quyết định tiền riêng |
| Kho quét nhận kiện là tự động báo đã hoàn tiền | Dùng một bằng chứng cho hai luồng; chăm sóc khách hàng thông báo sai dù chưa có chi | Tách nhận kho, duyệt nghĩa vụ, gửi lệnh và xác nhận chi; mỗi bước có bằng chứng riêng |
| Lấy tổng COD chia số kiện để hoàn một phần | Bỏ qua giá dòng hàng, giảm giá và phí; hoàn sai quyền hưởng | Lập bảng phân bổ đã được xác nhận theo dòng và cấu phần; thiếu dữ liệu thì chuyển xác minh, không tự chia đều |
| Hết thời gian chờ là tạo lệnh hoàn mới | Đồng nhất mất kết nối với thất bại; có thể chi hai lần | Giữ số đang xử lý và tra soát mã lệnh cũ; chỉ giải tỏa khi xác nhận thất bại không phát sinh chi |
| Trừ thiếu quỹ 50.000 vào tiền người mua được hoàn | Trộn lệch bàn giao COD với nghĩa vụ trả hàng; người mua bị thiếu tiền và nguyên nhân lệch bị che | Giữ số hoàn được duyệt, mở hồ sơ lệch riêng, kiểm tra biên nhận và bảng kê; xác định nguồn chi hợp lệ |
| Giảm giao dịch đã chi người bán để thể hiện thu hồi | Nhầm khoản phải thu với tiền đã về; sổ tiền không còn khớp ngân hàng | Giữ số đã chi gốc; ghi riêng số phải thu hồi, số thực nhận lại, số còn nợ và nguồn ứng nếu có |

## Bài thực hành

Bốn bài dưới đây độc lập, dùng đồng Việt Nam và không cộng dồn số liệu giữa các bài. Nêu giả định bổ sung nếu một quyết định cần chính sách ngoài dữ kiện đã cho.

### Bài 1. Phân bổ một khoản trả hàng đã đủ điều kiện

Đơn BT01 có X giá 120.000, Y giá 280.000 và phí giao 40.000, tổng COD thực thu 440.000. Biên nhận và bảng kê đều khớp; hàng đã giao đủ, người mua sau đó trả Y và kho xác nhận đạt. Chính sách giả định được duyệt: hoàn đúng giá Y, không hoàn phí giao; người bán hưởng giá hàng, đơn vị vận chuyển hưởng phí giao. Người có quyền đã duyệt nghĩa vụ hoàn theo chính sách này. Chưa chi người bán, chưa có lệnh hoàn; nguồn chi đúng quyền đã sẵn sàng.

**Đầu ra:** lập bảng số tiền hoàn, số còn thuộc người bán, phí còn thuộc đơn vị vận chuyển; tính A, D, P, N và một phép kiểm tra tổng. Phân biệt phần có thể lập lệnh với việc đã chi thành công.

### Bài 2. Giao một phần, sự kiện đến muộn và lệch bàn giao

Đơn BT02 có X giá 200.000 và Y giá 500.000, không phí; chung vận đơn nhưng nhật ký chỉ rõ từng sản phẩm. Biên nhận chứng minh thu 700.000 lúc 09:00, thiết bị mất mạng và gửi bản ghi lúc 09:30. Người mua chỉ nhận X; Y chưa được bàn giao và còn do nhân viên giữ. Hủy phần Y được chấp nhận lúc 09:05. Bưu cục nhận đúng Y lúc 09:20; cùng sự kiện nhận được gửi hai lần. Chính sách cho phép duyệt hoàn Y sau khi điểm nhận xác nhận đúng hàng. Quyết định hợp lệ duyệt 500.000, chưa phát lệnh hoàn. Cuối ca nhân viên chỉ bàn giao 650.000 so với biên nhận thu 700.000, chênh lệch chưa kết luận.

**Đầu ra:** viết bốn dòng kết luận về hàng, thực thu, nghĩa vụ hoàn và lệch tiền; viết ba quy tắc xử lý bản ghi thu đến muộn, quét trùng và thiếu bàn giao. Nêu hai nhóm bằng chứng phải đối chiếu và một điều kiện phải kiểm tra trước khi chi.

### Bài 3. Quét trùng và lệnh chuyển khoản chưa rõ kết quả

Một đơn gồm ba sản phẩm A, B, C, mỗi sản phẩm 300.000 đồng. COD 900.000 đồng, không có phí hay giảm giá trong COD. Cả ba đã được giao; người mua đã trả đủ bằng tiền mặt và có biên nhận. Nhân viên đã bàn giao đủ tiền cho bưu cục, chưa quyết toán người bán.

Người mua đề nghị trả B. Theo chính sách giả định của bài, chỉ hoàn sau khi kho nhận đúng sản phẩm và người có quyền duyệt. Kho nhận B đủ điều kiện và quét nhận hai lần cùng một sự kiện. Quyết định duyệt hoàn là 300.000 đồng.

Bộ phận chi gửi một lệnh chuyển khoản 300.000 đồng rồi mất kết nối. Người mua báo chưa nhận tiền và yêu cầu hoàn bằng tiền mặt ngay. Chưa có kết quả cuối cùng của lệnh chuyển khoản.

Hãy xác định:

1. Những trạng thái hàng và tiền hiện có thể khẳng định.
2. Số nghĩa vụ hoàn, số đang xử lý và số được phép lập thêm lệnh.
3. Có được hoàn tiền mặt thêm ngay không, và cần làm gì tiếp theo?
4. Khoản nào cần chặn khi quyết toán người bán? Phần còn lại được xử lý thế nào?
5. Bằng chứng nào còn thiếu để đóng hồ sơ tổng?

### Bài 4. Đã quyết toán người bán và hoàn bằng nguồn ứng

Đơn BT04 gồm X giá 600.000, Y giá 400.000, Z giá 200.000, không phí và giảm giá. COD 1.200.000 đã thu, đã giao đủ và đã chi đủ người bán. Kho nhận X trả lại đúng điều kiện; quyết định có thẩm quyền duyệt hoàn 600.000 và xác định người bán phải trả lại đúng 600.000 theo thỏa thuận của ca này. Đơn vị được duyệt dùng nguồn ứng 600.000 và đã hoàn thành công cho người mua. Sau đó người bán chuyển trả 200.000, có đối soát; chưa có khoản trả thêm. Bản tin xác nhận cùng giao dịch nhận 200.000 được gửi lại lần thứ hai.

**Đầu ra:** lập bảng tách đã chi người bán, nghĩa vụ hoàn và chi người mua, phải thu người bán, đã thu hồi, còn phải thu; xác định luồng nào đóng được. Viết bốn tiêu chí Given–When–Then kiểm tra giữ lịch sử, nhận tiền lặp, khoản phải thu còn mở và điều kiện đóng toàn bộ.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

### Bài 1

- Hoàn người mua 280.000; phần giá hàng còn thuộc người bán 120.000; phí giao còn thuộc đơn vị vận chuyển 40.000. Kiểm tra: 280.000 + 120.000 + 40.000 = 440.000. Không hoàn 320.000 vì chính sách của bài không hoàn phí.
- A = 280.000, D = 0, P = 0, N = 280.000. Đó là giới hạn lập lệnh mới sau kiểm tra các điều kiện đã cho, chưa phải bằng chứng người mua nhận tiền; khi gửi lệnh phải giữ chỗ và theo dõi kết quả.

### Bài 2

- Hàng: X đã giao, Y đã được bưu cục nhận lại đúng 1 lần về số lượng; gửi lại sự kiện không tạo Y thứ hai. Thu: giữ thực thu 700.000 lúc 09:00 và lưu thời điểm hệ thống nhận 09:30, không đặt thực thu về 0 vì yêu cầu hủy đến trước bản tin.
- Nghĩa vụ hoàn: 500.000 theo quyết định; chưa có chi hay lệnh đang xử lý nên A = 500.000, D = P = 0, N = 500.000. Lệch tiền: 700.000 − 650.000 = 50.000; không giảm tiền hoàn còn 450.000 và chưa quy trách nhiệm cá nhân khi chưa xác minh.
- Ba quy tắc: (1) ghép bản ghi thu đến muộn vào đúng lần giao và xét lại nhánh xử lý tiền theo sự thật thực thu; (2) nhận lại cùng mã sự kiện kho thì giữ nguyên số lượng, lưu dấu gửi lại; (3) mở hồ sơ thiếu bàn giao 50.000 riêng, có chủ xử lý và hạn tra soát, không bù vào hàng hoặc tiền hoàn.
- Đối chiếu nhóm nhật ký giao, bằng chứng bàn giao và biên bản nhận Y để chốt hàng; đối chiếu biên nhận thu, bảng kê COD, biên bản bàn giao tiền và tiền đang nộp để chốt lệch. Trước chi phải xác nhận nguồn được phép và đủ điều kiện, không coi N là tiền mặt sẵn dùng hay tự cho phép dùng tiền hồ sơ khác.

### Bài 3

1. Hàng đã giao đủ trong lần giao gốc; B đã được kho nhận lại và đủ điều kiện; A, C vẫn ở người mua. Tiền đã thực thu và bưu cục đã nhận đủ. Hai lần gửi cùng sự kiện quét không tạo hai sản phẩm B hoặc hai khoản hoàn.
2. `A = 300.000`, `D = 0`, `P = 300.000`, nên `N = 0` đồng. Việc người mua chưa thấy tiền không đủ để đưa `P` về 0.
3. Không chi thêm tiền mặt lúc chưa rõ lệnh cũ. Tra soát theo mã lệnh, giao người chịu trách nhiệm và hạn phản hồi. Nếu lệnh thành công thì ghi hoàn thành; nếu thất bại được xác nhận thì giải tỏa giữ chỗ và thực hiện lại bằng phương thức được phép sau khi xác minh.
4. Chặn 300.000 đồng cho phần hoàn trong giả định chính sách cho phép. Phần 600.000 đồng của A, C có thể được xét giải tỏa theo các điều kiện quyết toán còn lại, không mặc nhiên giữ cả 900.000 đồng và cũng không tự chi cả khoản đang cần hoàn.
5. Còn thiếu kết quả cuối cùng của lệnh chi, đối soát chi hoàn và kết quả xử lý phần quyết toán người bán. Luồng hàng B đã xong không thay thế các bằng chứng này.

### Bài 4

| Khoản theo dõi | Kết quả đúng | Giải thích |
|---|---|---|
| Đã chi người bán | 1.200.000 | Giữ lịch sử thanh toán gốc, không sửa còn 600.000 |
| Nghĩa vụ và đã hoàn người mua | A = D = 600.000; P = 0; N = 0 | Kết quả thành công đã được xác nhận; không còn phần để lập lệnh hoàn mới |
| Người bán phải trả lại | 600.000 | Theo quyết định và thỏa thuận đã cho, không phải tự động suy từ trạng thái hàng |
| Đã thu hồi | 200.000 | Một giao dịch thực nhận; bản tin lặp không thành 400.000 |
| Còn phải thu | 400.000 | 600.000 − 200.000; nguồn ứng không làm khoản phải thu biến mất |

Luồng hàng X và hoàn tiền người mua có thể đóng vì đủ bằng chứng; thu hồi người bán chưa đóng vì còn 400.000, nên không đóng hồ sơ tổng. Bốn tiêu chí kiểm thử:

1. **Given** đã chi người bán 1.200.000, **When** duyệt trả X và hoàn người mua, **Then** giao dịch gốc không đổi, ghi riêng nghĩa vụ và nguồn ứng vì đây là các sự kiện khác nhau.
2. **Given** đã ghi nhận giao dịch thu hồi 200.000, **When** nhận lại cùng kết quả, **Then** tổng thu hồi vẫn 200.000 và còn phải thu 400.000 vì không phát sinh dòng tiền thứ hai.
3. **Given** người mua đã nhận 600.000 nhưng người bán mới trả 200.000, **When** rà soát công nợ, **Then** hiện phải thu 400.000 với người phụ trách và hạn xử lý; không dùng trạng thái hoàn tiền để xóa công nợ.
4. **Given** còn phải thu 400.000, **When** yêu cầu đóng hồ sơ tổng, **Then** chưa cho đóng. Chỉ đóng khi số dư được xử lý theo bằng chứng và quyết định hợp lệ, không còn lệnh chưa rõ hay nghĩa vụ bị bỏ sót; nếu chuyển hồ sơ phải giữ liên kết và người tiếp nhận.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã duyệt hoàn” không thể dùng thay “đã hoàn thành chi tiền” trên màn hình chăm sóc khách hàng?
2. Mã vận đơn có đủ để phân biệt hai lần thu thực tế và hai lần gửi lại cùng một bản ghi không? Cần bổ sung gì?
3. Tại sao việc người giữ kiện thay đổi không tự quyết định ai phải chịu khoản tiền chênh lệch?
4. Một sự kiện giao thành công của lần giao cũ đến sau khi kho đã nhận hàng hoàn có được ghi đè trạng thái hiện tại không? Vì sao?
5. Vì sao công thức N = A − D − P không thay thế kiểm tra nguồn tiền và quyền chi?
6. Nếu người mua đã nhận đủ tiền hoàn, còn khoản phải thu người bán chưa thu được thì những phần nào đã xong và phần nào chưa xong?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Duyệt xác lập nghĩa vụ và điều kiện thực hiện; hoàn thành cần bằng chứng chi thành công. Dùng chung nhãn sẽ khiến người mua bị báo sai và bộ phận chi mất dấu lệnh chưa rõ kết quả.
2. Không đủ. Cần mã giao dịch thu, mã sự kiện và ngữ cảnh lần giao, số tiền, thời điểm, người thu cùng biên nhận để tách hai lần nhận tiền thật khỏi một bản ghi bị gửi lại; không gộp chỉ vì cùng vận đơn.
3. Bàn giao xác định ai đang giữ và cần cung cấp bằng chứng, còn trách nhiệm cuối cùng cần căn cứ về nguyên nhân, thỏa thuận và quyết định đúng quyền. Có thể là lỗi ghi nhận hoặc tiền đang nộp, không mặc nhiên là thất thoát do người giữ kiện.
4. Không ghi đè tự động. Liên kết đúng lần giao, giữ cả thời điểm nghiệp vụ và thời điểm nhận tin; bản tin cũ chỉ bổ sung lịch sử, xung đột cần xác minh để tránh làm mất dấu kiện đã về kho.
5. N giới hạn nghĩa vụ còn có thể lập lệnh, không biểu thị số dư được phép sử dụng. Vẫn phải kiểm tra nguồn, người nhận, quyền và hạn mức, nếu không có thể chi tiền của hồ sơ khác dù không vượt nghĩa vụ này.
6. Hoàn tiền người mua đã xong nếu kết quả chi có thể đối soát và không còn lệnh treo; luồng hàng đánh giá theo bằng chứng nhận hàng riêng. Thu hồi người bán vẫn mở, nên hồ sơ tổng chưa hoàn tất nếu chưa có cách xử lý hoặc chuyển giao nghĩa vụ hợp lệ.

</details>

## Checklist nghiệm thu

- [ ] Phạm vi hủy hoặc trả chỉ rõ dòng hàng, số lượng, kiện và lần giao; không mặc định hủy cả đơn.
- [ ] Mỗi khoản thực thu còn nguyên mã giao dịch, biên nhận và số tiền sau thao tác hủy hoặc trả.
- [ ] Bảng kê COD và biên bản bàn giao cho phép xác định người giữ tiền hoặc trạng thái đang nộp ở từng chặng.
- [ ] Bảng phân bổ làm rõ giá hàng, phí, giảm giá và căn cứ hoàn; tổng các phần khớp với dữ kiện ca kiểm thử.
- [ ] Quyết định hoàn có người duyệt, phiên bản, số tiền và điều kiện; nhận kho đơn lẻ không tự tạo kết quả chi.
- [ ] Quét trùng, yêu cầu trùng và kết quả chi gửi lại không tăng số lượng hay cộng nghĩa vụ hoặc dòng tiền.
- [ ] Sự kiện đến muộn gắn đúng lần giao, lưu hai mốc thời gian và không ghi đè trạng thái hàng đã kiểm chứng.
- [ ] Lệnh chưa rõ kết quả tiếp tục giữ chỗ; mọi thử lại phải chứng minh không vượt A − D − P và đáp ứng quyền, nguồn, người nhận.
- [ ] Lệch COD có số dư, bằng chứng, người phụ trách và hạn tra soát riêng; không sửa tiền hoàn để che lệch.
- [ ] Tách đã chi người bán, phải thu hồi, thực thu hồi và nguồn ứng; đóng tổng chỉ khi từng luồng đủ bằng chứng hoặc có chuyển giao nghĩa vụ truy được.

## Tổng kết

Điểm cốt lõi của bài là không để một chữ “hủy” che khuất hai tài sản đang di chuyển ngược chiều: hàng quay về và tiền trả lại. BA cần giữ liên kết giữa giao dịch thu, phạm vi hàng trả, quyết định hoàn và lệnh chi; đồng thời tách chúng đủ rõ để quét trùng, cập nhật muộn hay lệch COD không làm mất dấu hàng, mất dấu tiền hoặc phát sinh chi hai lần.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu nguyên tắc và chốt yêu cầu với bộ phận có trách nhiệm; không tự suy ra mức hoàn, phí hay thời hạn cho mọi hợp đồng COD từ ví dụ học tập. Với văn bản pháp luật, tra cứu tình trạng hiệu lực và văn bản liên quan tại thời điểm áp dụng.

1. [Luật Bảo vệ quyền lợi người tiêu dùng số 19/2023/QH15 — Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/)
   - Tra cứu quyền, trách nhiệm và cơ chế xử lý yêu cầu của người tiêu dùng để xác nhận căn cứ tiếp nhận trả hàng, thông tin và hoàn tiền; tìm theo số văn bản tại nguồn chính thức.
2. [Luật Kế toán số 88/2015/QH13 — Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/)
   - Tra cứu yêu cầu về chứng từ, ghi nhận và điều chỉnh thông tin kế toán khi chốt dấu vết thu COD, bàn giao, chi hoàn và thu hồi; tìm theo số văn bản cùng các sửa đổi liên quan.
3. [GS1 — EPCIS](https://www.gs1.org/standards/epcis)
   - Tra cứu mô hình sự kiện truy xuất hàng hóa, thời điểm sự kiện và thông tin bối cảnh để liên kết quét mã, giao nhận và nhận hoàn; không dùng sự kiện hàng thay xác nhận chi tiền.
