# Điều kiện bắt đầu, tạm dừng và kết thúc đồng hồ dịch vụ

> Đồng hồ dịch vụ đo một nghĩa vụ đã được chấp thuận cho đúng phần hàng, không đo mọi khoảng thời gian mà kiện còn nằm trong mạng vận chuyển. Muốn giải thích được kết quả đúng hạn hay trễ hạn, phải chỉ ra sự kiện bắt đầu, khoảng thời gian được loại trừ, bằng chứng kết thúc và phiên bản quy tắc đã sử dụng.

## Mục tiêu học tập

- Xác định sự kiện và bằng chứng bắt đầu cho từng nghĩa vụ lấy, vận chuyển, giao hoặc hoàn của đúng kiện.
- Thiết kế điều kiện tạm dừng, quyền phê duyệt và phạm vi hiệu lực mà không làm mất trách nhiệm giữ hàng.
- Tính thời gian trong lịch sau khi hợp nhất các khoảng loại trừ, kể cả khi nhiều lý do chồng nhau.
- Kiểm chứng kết quả giao khi POD được đồng bộ muộn, bản tin bị gửi trùng hoặc các sự kiện đến sai thứ tự.
- Lập phiếu kết quả và tiêu chí nghiệm thu tách thời gian giao khỏi tình trạng thu, nộp và đối soát COD.

## Bối cảnh và phạm vi

Một nhân viên tạo vận đơn lúc 08:00, kho thực nhận kiện lúc 10:00, người giao quét “khách vắng” lúc 16:00 và khách nhận hàng vào sáng hôm sau. Nếu không xác định rõ đang đo nghĩa vụ gì, cả bốn thời điểm đều có thể bị dùng nhầm làm mốc tính dịch vụ. Kết quả báo cáo khi đó có vẻ chính xác đến từng phút nhưng lại không phản ánh điều doanh nghiệp đã cam kết.

Bài học xây dựng cách mô tả điều kiện vận hành của đồng hồ trong dịch vụ lấy hàng, vận chuyển, giao nhận và chuyển hoàn. Các mã, lịch làm việc, lý do tạm dừng và ngân sách thời gian bên dưới là chính sách giả định để học, không phải điều khoản chung của các hãng vận chuyển hoặc kết luận pháp lý về bồi thường.

## 1. Một đồng hồ phải gắn với một nghĩa vụ xác định

“Thời gian xử lý đơn” là một tên gọi quá rộng nếu chưa biết đơn vị nào được đo. Cần phân biệt các đối tượng:

| Đối tượng | Vai trò trong luồng logistics | Tác động đến đồng hồ |
| --- | --- | --- |
| Đơn hàng | Yêu cầu thương mại, có thể thực hiện từ nhiều nguồn hoặc giao nhiều phần | Không mặc định một kết quả của một kiện hoàn tất mọi nghĩa vụ trên đơn |
| Kiện hàng | Đơn vị vật lý được nhận giữ, bàn giao, giao hoặc hoàn | Có thể là phạm vi của một đồng hồ giao; phải biết kiện nào được chấp nhận |
| Vận đơn | Hồ sơ/phạm vi dịch vụ vận chuyển và các mã tham chiếu | Có thể tham chiếu nhiều kiện; phải chốt cách tổng hợp kết quả |
| Lần giao | Một lượt thực hiện giao trong phạm vi đã xác định | Giao thất bại thường kết thúc lượt thực hiện, không tự kết thúc nghĩa vụ giao |
| Khoản thu và bảng kê COD | Số tiền thực thu, nộp, chuyển trả và bằng chứng đối chiếu | Có quy trình và thời hạn riêng; không đồng nhất với kết quả giao hàng |

Một **phiên đồng hồ** là một lần đo cụ thể, chẳng hạn: “hoàn tất giao kiện `K-A`, theo dịch vụ `GIAO-8H-v1`, bắt đầu từ xác nhận thực nhận kiện”. Nó cần có định danh ổn định để bản tin gửi lại không tạo một phiên đo mới.

Ví dụ các nghĩa vụ có thể được đo riêng:

- Xác nhận tiếp nhận yêu cầu lấy hàng trong một khoảng thời gian.
- Thực hiện lấy phần hàng đã được chấp nhận theo lịch.
- Bàn giao kiện từ kho xuất sang kho đích trong một chặng.
- Giao thành công cho người nhận theo điều kiện dịch vụ.
- Thực hiện một lần giao hợp lệ đầu tiên, nếu đây là mục tiêu được thỏa thuận.
- Nhận hoàn kiện về địa điểm đã chỉ định.
- Đối soát khoản COD hoặc chuyển tiền cho chủ hàng.

Hai mục tiêu “đã có lần giao đầu tiên” và “đã giao thành công” có thể dùng cùng một nhật ký nhưng có điều kiện kết thúc khác nhau. Không đặt cùng tên đồng hồ rồi thay đổi cách hiểu theo kết quả thuận lợi hơn.

**Bộ câu hỏi tối thiểu trước khi tính:** đo cái gì, cho đối tượng nào, từ sự kiện nào đến sự kiện nào, đếm theo lịch nào, loại trừ khoảng nào và bằng chứng nào đủ sức xác nhận các mốc đó?

## 2. Tách trạng thái hàng khỏi trạng thái đo thời gian

Trạng thái vận hành giải thích hàng đang được xử lý ra sao. Trạng thái đồng hồ giải thích thời gian của một nghĩa vụ đang được tính thế nào. Hai lớp liên quan nhưng không thể dùng thay nhau.

| Trạng thái đồng hồ dùng trong bài | Ý nghĩa | Không được suy ra |
| --- | --- | --- |
| Chưa bắt đầu | Chưa có sự kiện bắt đầu đáp ứng đủ điều kiện | Không có yêu cầu khách hàng; không có hàng trong hệ thống |
| Đang tính | Đồng hồ đã bắt đầu, chưa đóng, không nằm trong khoảng loại trừ hợp lệ | Kiện đang di chuyển liên tục; mọi phút ngoài lịch đều được tính |
| Tạm dừng | Có ít nhất một lý do loại trừ đang có hiệu lực theo chính sách | Đơn vị vận chuyển được ngừng bảo quản, ngừng theo dõi hoặc không cần người xử lý |
| Đã đóng có kết quả | Đã nhận sự kiện kết thúc hợp lệ và lưu kết quả của nghĩa vụ | Tất cả nghĩa vụ khác, nhất là COD, đều đã xong |
| Đã chấm dứt không hoàn thành | Nghĩa vụ được hủy/chuyển hướng theo quyết định có căn cứ | Đã giao thành công hoặc đạt SLA |

“Đã quá ngân sách” nên được hiểu là một kết quả/cờ đánh giá của đồng hồ, không phải lý do để xóa thời gian đã chạy. Đồng hồ còn mở vẫn có thể trễ; kiện vẫn cần được giao hoặc xử lý ngoại lệ.

Cũng không cần tạo một lý do tạm dừng nghiệp vụ chỉ vì đã hết giờ làm việc. Nếu lịch đo là 08:00–18:00, thời gian ngoài lịch không được tính theo cấu hình lịch, nhưng không phải một yêu cầu “khách hẹn lại” mới. Báo cáo nên phân biệt **ngoài lịch** với **được loại trừ bởi một lý do nghiệp vụ**, vì trách nhiệm và cách kiểm chứng khác nhau.

```mermaid
flowchart TD
    A["Yêu cầu và phạm vi dịch vụ đã xác định"] --> B["Chưa bắt đầu đồng hồ"]
    B --> C{"Đủ điều kiện và bằng chứng bắt đầu?"}
    C -->|Chưa| D["Chờ căn cứ, giao người xử lý"]
    D --> C
    C -->|Đủ| E["Đang tính theo lịch và phiên bản quy tắc"]
    E --> F{"Có lý do loại trừ được chấp thuận?"}
    F -->|Có| G["Tạm dừng trong đúng phạm vi hiệu lực"]
    G --> H{"Còn lý do loại trừ nào hiệu lực?"}
    H -->|Còn| G
    H -->|Hết| E
    E --> I{"Có bằng chứng kết thúc hợp lệ?"}
    I -->|Có| J["Đóng đồng hồ và lưu kết quả"]
    I -->|Chưa| E
    G --> I
    J --> K["Theo dõi nghĩa vụ khác và lưu lịch sử"]
```

Sơ đồ cho phép gặp bằng chứng kết thúc trong lúc có lý do tạm dừng. Việc đó có hợp lệ hay là xung đột cần xác minh phải do quy tắc dịch vụ quyết định; không mặc định phần mềm được từ chối một POD có thật chỉ vì cờ tạm dừng chưa được đóng.

## 3. Điều kiện bắt đầu: sự kiện nào làm phát sinh nghĩa vụ đang đo?

Để diễn đạt một điều kiện bắt đầu có thể nghiệm thu, nên ghi đủ bốn phần:

1. **Sự kiện kích hoạt:** chẳng hạn “bên vận chuyển xác nhận thực nhận kiện”.
2. **Điều kiện phải đúng:** kiện thuộc dịch vụ đã chấp nhận, nhận đủ dữ liệu bắt buộc, địa chỉ hoặc vùng phục vụ đã được xác minh theo quy trình.
3. **Phạm vi và thời điểm hiệu lực:** kiện nào, phần hàng nào, mốc xảy ra nào được dùng.
4. **Căn cứ xác nhận:** bảng kê nhận, xác nhận của bên nhận, nhật ký kiểm nhận hoặc bằng chứng khác theo thỏa thuận.

Một số lựa chọn cần được chốt riêng, không coi là mặc định:

| Nghĩa vụ | Mốc bắt đầu có thể được thỏa thuận | Mốc dễ bị lấy nhầm |
| --- | --- | --- |
| Phản hồi yêu cầu lấy hàng | Tiếp nhận yêu cầu hợp lệ trong kênh được công bố | Khách bắt đầu soạn yêu cầu trên thiết bị |
| Thực hiện lấy hàng | Yêu cầu được chấp nhận hoặc bắt đầu cửa sổ hẹn, tùy dịch vụ | Chỉ mới tạo mã vận đơn |
| Vận chuyển một chặng | Bàn giao thực tế được bên nhận chặng xác nhận | Lập chuyến dự kiến nhưng chưa xếp kiện |
| Giao thành công | Kiện được hãng chấp nhận theo phạm vi hợp đồng | In nhãn hoặc đồng bộ danh sách dự kiến |
| Chuyển hoàn | Quyết định hoàn có hiệu lực hoặc bên vận chuyển nhận hàng để hoàn, tùy nghĩa vụ | Người giao tự chọn lý do “khách từ chối” |
| Đối soát COD | Kết thúc kỳ hoặc nhận bảng kê đủ điều kiện, theo quy tắc riêng | Chỉ thấy trạng thái giao thành công |

### 3.1. Đủ dữ liệu và đã nhận hàng là hai việc khác nhau

Nếu thiếu số điện thoại nhưng hãng đã nhận kiện vật lý, không được sửa lịch sử thành “chưa nhận hàng” để trì hoãn bắt đầu đo. Cần xác định chính sách đã chấp thuận cho phép điều gì:

- Chưa chấp nhận dịch vụ, đang giữ hàng chờ xác minh với trách nhiệm giữ hàng riêng.
- Đã chấp nhận dịch vụ, bắt đầu đồng hồ và mở ngoại lệ dữ liệu.
- Đã chấp nhận, có một khoảng tạm dừng hợp lệ sau khi đủ căn cứ.

Ba phương án có hệ quả khác nhau. Nhân viên không được tự chọn phương án sau khi thấy kiện có nguy cơ trễ.

### 3.2. Một lần bắt đầu không bị nhân lên bởi nhiều bản tin

Bảng kê nhận `BG-01` được tải lên lại ba lần vẫn có thể chỉ chứng minh một lần thực nhận. Đồng hồ phải liên kết với sự kiện có hiệu lực, không bắt đầu lại từ thời điểm bản tin cuối.

Nếu cùng định danh sự kiện nhưng hai bản tin có nội dung khác nhau, đó là xung đột cần xác minh. Không dùng cách “bản đến sau thắng” để giải quyết chênh lệch thời gian hoặc phạm vi kiện.

### 3.3. Nhận một phần phải xác định phần nào đã bắt đầu

Vận đơn dự kiến có ba kiện nhưng thực nhận hai kiện thì có hai khả năng nghiệp vụ khác nhau:

- Đo theo kiện: bắt đầu cho hai kiện đã được chấp nhận; kiện thứ ba chưa có mốc bắt đầu.
- Đo theo lô chỉ chấp nhận khi đủ: hồ sơ lô chưa đạt điều kiện nhận dịch vụ; vẫn phải lưu rõ ai đang giữ hai kiện đã bàn giao và bước xử lý tiếp.

Không suy từ bảng kê dự kiến rằng cả ba kiện đã bắt đầu. Cũng không bỏ đo hai kiện đã được chấp nhận chỉ vì phần còn lại chưa có mặt.

## 4. Điều kiện tạm dừng: có lý do chưa đủ, cần quyền và hiệu lực

Tạm dừng không phải công cụ làm đẹp tỷ lệ đúng hạn. Mỗi khoảng loại trừ phải trả lời được:

| Thông tin cần chốt | Ví dụ diễn đạt đủ rõ |
| --- | --- |
| Lý do được phép | Người có quyền yêu cầu giữ kiện đến thời điểm đã thống nhất |
| Đối tượng áp dụng | Chỉ `K-B`, không áp dụng cho `K-A` cùng vận đơn |
| Bằng chứng phát sinh | Yêu cầu khách có liên kết kiện, nội dung và thời điểm |
| Người/bộ phận chấp thuận | Điều phối được phân quyền theo dịch vụ, có lưu quyết định |
| Thời điểm bắt đầu hiệu lực | 12:00 theo bằng chứng đã được duyệt, không phải giờ bấm nút tùy ý |
| Điều kiện hết hiệu lực | Đã nhận đủ địa chỉ hoặc đến giờ giữ hàng kết thúc |
| Giới hạn | Tối đa theo chính sách; vượt giới hạn chuyển người có quyền xử lý |
| Công việc vẫn phải làm | Bảo quản, cập nhật nơi giữ, liên lạc, nhắc xử lý và theo dõi quá hạn tạm dừng |

**Yêu cầu tạm dừng**, **phê duyệt tạm dừng** và **khoảng thời gian được loại trừ** là ba dữ kiện khác nhau. Có thể tạo yêu cầu rồi bị từ chối; khi đó không được trừ thời gian chỉ vì hồ sơ yêu cầu đã tồn tại.

Nếu chính sách cho phép phê duyệt sau với hiệu lực từ lúc yêu cầu có bằng chứng, cần quy định rõ điều kiện đó. Không mặc định ai cũng được lùi giờ. Lịch sử phải giữ cả lúc sự việc xảy ra và lúc quyết định được ghi nhận.

### 4.1. Phân biệt nguyên nhân và quyền loại trừ

| Tình huống | Cách phân tích đúng |
| --- | --- |
| Người nhận xin giữ hàng đến ngày khác | Kiểm quyền yêu cầu, điều kiện dịch vụ và chấp thuận; chỉ sau đó mới quyết định khoảng loại trừ |
| Không liên hệ được khách | Ghi nhận lần liên hệ/lần giao và bằng chứng; không tự coi toàn bộ thời gian chờ là thời gian được trừ |
| Kho thiếu nhân lực hoặc lỡ chuyến nội bộ | Ghi nguyên nhân vận hành; không mặc định được dừng cam kết với khách |
| Thiết bị mất mạng | Xử lý bằng chứng và đồng bộ; không mặc định kiện ngừng thực hiện dịch vụ |
| Tạm hạn chế tuyến | Xác định chính sách áp dụng và các kiện chịu tác động; không sửa hàng loạt mọi đồng hồ |
| Hàng bị giữ để xác minh theo yêu cầu có thẩm quyền | Theo đúng căn cứ, phạm vi, người quyết định và quy tắc đã được chấp thuận; không suy một quy tắc pháp lý chung |

Một sự cố có thể giải thích vì sao trễ nhưng vẫn được tính vào thời gian dịch vụ. Hai câu hỏi “nguyên nhân là gì?” và “có được loại trừ không?” phải có câu trả lời riêng.

### 4.2. Nhiều lý do chồng nhau không làm thời gian biến mất hai lần

Giả sử cùng một kiện có hai khoảng loại trừ hợp lệ:

- Thiếu địa chỉ đã được yêu cầu bổ sung: 12:00–15:00.
- Khách xin giữ hàng theo cuộc hẹn: 14:00–16:00.

Thời gian đồng hồ không tính là hợp của hai khoảng: **12:00–16:00, tức 4 giờ**, không phải 3 + 2 = 5 giờ. Vẫn giữ hai hồ sơ nguyên nhân để biết ai phải xử lý, nhưng chỉ loại trừ một lần cho mỗi phút thuộc lịch đo.

Đến 15:00, lý do địa chỉ đã hết nhưng lý do hẹn còn hiệu lực; đồng hồ chưa chạy lại. Đến 16:00 mới hết toàn bộ lý do của kiện này. Một thao tác “đóng lý do” không được tự đóng các lý do khác.

### 4.3. Tạm dừng đo không đồng nghĩa bỏ quản lý hàng

Kiện vẫn phải có bên giữ được xác nhận, nơi lưu và công việc tiếp theo. Một hồ sơ tạm dừng vô thời hạn mà không có người phụ trách có thể che giấu tồn đọng.

Cần có thời điểm rà soát hoặc giới hạn xử lý; khi quá hạn đó thì cảnh báo/chuyển cấp theo chính sách. Không tự đánh dấu giao thành công, hoàn thành hoàn hàng hoặc tiếp tục kéo dài tạm dừng chỉ để giữ đồng hồ chưa trễ.

## 5. Chạy tiếp, kết thúc và chấm dứt không phải cùng một thao tác

### 5.1. Chạy tiếp giữ nguyên phần thời gian đã sử dụng

Khi hết điều kiện loại trừ, phiên đồng hồ tiếp tục với phần ngân sách còn lại. Ví dụ đã tính 3 giờ trong ngân sách 8 giờ thì sau khi chạy tiếp còn 5 giờ, không quay lại 8 giờ.

Nếu thay đổi dịch vụ thật sự được chấp thuận, phải lưu phiên bản điều kiện mới và cách xử lý thời gian đã phát sinh. Có thể cần một nghĩa vụ mới, một kết quả điều chỉnh hoặc giữ nguyên nghĩa vụ cũ. Không dùng thao tác “đổi gói” làm cách xóa lịch sử trễ.

### 5.2. Kết thúc cần đúng kết quả và đúng bằng chứng

Mô tả điều kiện kết thúc theo cấu trúc: **sự kiện + điều kiện hợp lệ + phạm vi + bằng chứng + mốc hiệu lực**.

Ví dụ cho đồng hồ giao thành công theo kiện:

> Khi người nhận hợp lệ chấp nhận đúng kiện trong một lần giao được xác định, và POD đáp ứng yêu cầu của dịch vụ, đóng đồng hồ của kiện đó tại thời điểm giao được xác nhận. Không đóng đồng hồ của các kiện còn lại chỉ vì dùng chung vận đơn.

Các điểm cần chốt thêm:

- Người ký/nhận có đúng vai trò hoặc thuộc trường hợp nhận thay được phép không?
- POD chỉ xác nhận một kiện hay toàn bộ tập kiện đã nêu rõ?
- Khi có bảo lưu thiếu/hỏng, nghĩa vụ nào hoàn tất, nghĩa vụ nào vẫn mở?
- Nếu mục tiêu là “thực hiện lần giao đầu tiên”, thế nào là một lần hợp lệ và bằng chứng nỗ lực giao là gì?
- Nếu đo nhận hoàn, ai là bên phải xác nhận nhận lại và tại địa điểm nào?

Một ảnh chụp nhãn, một trạng thái do đối tác gửi hoặc một lượt quét xuất kho không mặc nhiên đủ kết thúc giao cho khách.

### 5.3. Thất bại của lần giao không tự dừng nghĩa vụ giao

Lần giao `LG-01` kết thúc với lý do khách vắng có thể là một kết quả hợp lệ của **lần giao**. Nếu cam kết là giao thành công, đồng hồ giao vẫn tiếp tục, trừ khi có điều kiện tạm dừng được chấp thuận hoặc quyết định chấm dứt nghĩa vụ đó.

Khi tạo `LG-02`, không mở lại từ đầu cùng đồng hồ giao thành công. Số lần thực hiện tăng, nhưng ngân sách không tự được cấp lại.

### 5.4. Hoàn hàng và hủy dịch vụ cần kết quả riêng

Người gửi chấp thuận hoàn không có nghĩa kiện đã quay về. Với nghĩa vụ giao ban đầu, doanh nghiệp cần quy định cách chấm dứt và phân loại kết quả; với nghĩa vụ hoàn, cần điều kiện bắt đầu/kết thúc riêng.

Không dán nhãn “đạt giao hàng” cho một kiện chuyển hoàn chỉ vì hồ sơ được đóng. Kết quả nên phân biệt giao thành công, chấm dứt theo chỉ dẫn, chưa đủ bằng chứng và ngoại lệ đang chờ xử lý. Cách đưa các nhóm vào mẫu số tỷ lệ đúng hạn là một quy tắc báo cáo phải được chốt, không tự suy từ trạng thái đóng.

## 6. Tính thời gian sao cho có thể kiểm lại

Đối với một phiên đồng hồ đã xác định, có thể mô tả phép tính như sau:

```text
Thời gian được tính
= thời lượng của các khoảng nằm trong lịch đo,
  từ mốc bắt đầu đến mốc kết thúc hoặc thời điểm chốt,
  sau khi bỏ phần giao với hợp các khoảng loại trừ hợp lệ.

Ngân sách còn lại = ngân sách đã chấp thuận − thời gian được tính.
```

Không lấy tổng giờ theo đồng hồ treo tường rồi trừ riêng toàn bộ giờ nghỉ và toàn bộ giờ tạm dừng nếu hai tập thời gian đó chồng nhau. Mỗi phút chỉ có một quyết định có tính hay không tính.

Ví dụ một khoảng giữ hàng 17:00–09:00 hôm sau, lịch 08:00–18:00 mỗi ngày: phần loại trừ tác động đến phép tính chỉ là 17:00–18:00 và 08:00–09:00, tức 2 giờ. Phần 18:00–08:00 vốn đã ngoài lịch, không được trừ thêm lần nữa.

Cần chốt quy ước biên để hai người tính ra cùng kết quả:

- Bài này dùng các khoảng thời gian dạng **[bắt đầu, kết thúc)**, tính từ mốc đầu và không đếm lại mốc cuối.
- Các mốc đều có ngày và múi giờ; số liệu ví dụ dùng UTC+07:00.
- Khi kiểm kết quả hoàn tất, thời gian bằng đúng ngân sách được coi là đúng hạn trong chính sách minh họa.
- Với đồng hồ còn mở, tới đúng hạn có thể hiển thị “đến hạn”; quá mốc đó mà chưa có kết thúc hợp lệ thì cảnh báo trễ theo quy tắc đã chọn.
- Không làm tròn từng đoạn để cộng rồi làm tròn lần nữa. Quy định đơn vị gốc, độ chính xác và cách hiển thị cuối cùng.
- Khoảng có kết thúc sớm hơn bắt đầu là dữ liệu cần xử lý, không lặng lẽ biến thành 0.

Nếu nguồn chỉ có độ chính xác đến phút, không nên hiển thị một kết luận chính xác giả đến từng giây. Độ chính xác của bằng chứng và quy tắc xử lý mốc sát hạn cần được người nghiệp vụ chấp nhận.

## 7. Ví dụ hoàn chỉnh: hai kiện, hai lý do tạm dừng và POD đồng bộ muộn

### 7.1. Dữ kiện và chính sách dịch vụ

Đơn `DH-805`, vận đơn `VD-805` có hai kiện: `K-A` và `K-B`. Tổng COD 600.000 đồng, phân bổ được chủ hàng chấp nhận: `K-A` 400.000 đồng, `K-B` 200.000 đồng. Dịch vụ cho phép giao theo kiện và thu theo phần được nhận.

Chính sách `GIAO-8H-v1` của tình huống:

| Thuộc tính | Giá trị đã thống nhất |
| --- | --- |
| Nghĩa vụ | Giao thành công từng kiện cho người nhận |
| Bắt đầu | Hãng xác nhận thực nhận kiện có đủ điều kiện dịch vụ |
| Ngân sách | 8 giờ trong lịch đo cho mỗi kiện |
| Lịch | D1 và D2 đều là ngày có lịch 08:00–18:00; không có ngày nghỉ trong tình huống |
| Múi giờ | UTC+07:00 cho toàn bộ các mốc |
| Tạm dừng được phép | Chờ bổ sung địa chỉ và giữ theo yêu cầu khách, có bằng chứng và phê duyệt |
| Hiệu lực phê duyệt | Có thể từ mốc yêu cầu được chứng minh nếu điều phối duyệt trong 15 phút; không lùi trước mốc yêu cầu |
| Chạy tiếp | Khi không còn lý do loại trừ hợp lệ; giữ thời gian đã tính |
| Kết thúc | Giao đúng kiện, đúng lần giao, có POD hợp lệ; dùng thời điểm giao được xác minh |
| Khách vắng | Tự nó không tạo khoảng loại trừ trong chính sách này |
| COD | Giao, thu, nộp và đối soát là các mốc riêng; thiếu nộp không tự mở lại đồng hồ giao |

Địa chỉ ban đầu của `K-B` đã được chấp nhận; đến D1 12:00, khách yêu cầu thay đổi nhưng cần bổ sung địa chỉ mới. Vì vậy khoảng chờ dưới đây là một phát sinh sau nhận, không phải cách che việc nhận hàng khi chưa đủ dữ liệu bắt buộc.

### 7.2. Nhật ký nghiệp vụ có hiệu lực

| Mốc xảy ra | Sự kiện và bằng chứng | Phạm vi | Tác động đến đồng hồ |
| --- | --- | --- | --- |
| D1 09:00 | Bảng kê `BG-805` được hãng xác nhận nhận đủ hai kiện | `K-A`, `K-B` | Bắt đầu hai phiên đo, mỗi phiên ngân sách 8 giờ |
| D1 12:00 | Khách yêu cầu đổi địa chỉ cho `K-B`, chưa đủ địa chỉ mới; hồ sơ `YC-ADR` có bằng chứng | Chỉ `K-B` | Đề nghị khoảng loại trừ từ 12:00 |
| D1 12:10 | Điều phối phê duyệt `PA-ADR`, hiệu lực từ 12:00 theo quy tắc | Chỉ `K-B` | `K-B` tạm dừng; không ảnh hưởng `K-A` |
| D1 14:00 | Khách đồng thời xin giữ `K-B` đến 16:00, hồ sơ `YC-HEN` | Chỉ `K-B` | Tạo lý do thứ hai, chưa phải một lần bắt đầu mới |
| D1 14:05 | Điều phối phê duyệt `PA-HEN`, hiệu lực 14:00–16:00 | Chỉ `K-B` | Giữ cả hai hồ sơ nguyên nhân; thời gian chồng chỉ trừ một lần |
| D1 15:00 | Địa chỉ mới đã đủ, điều phối đóng lý do `PA-ADR` với bằng chứng | Chỉ `K-B` | Lý do hẹn còn hiệu lực, chưa chạy lại |
| D1 16:00 | Hết khoảng giữ theo hẹn, không còn lý do loại trừ khác | Chỉ `K-B` | Chạy tiếp, giữ 3 giờ đã tính trước 12:00 |
| D1 16:30 | `LG-A-01` giao `K-A`, POD `POD-A` hợp lệ; thu 400.000 đồng | `K-A` | Kết thúc tại 16:30 khi bằng chứng được xác minh |
| D1 17:30 | `LG-B-01` không giao được vì khách vắng, có ghi nhận lần giao | `K-B` | Kết thúc lần giao, đồng hồ giao thành công vẫn mở |
| D1 18:40 | Máy chủ mới nhận POD-A do thiết bị mất mạng; tiếp nhận hai lần cùng sự kiện | `K-A` | Một kết thúc ở 16:30, không dùng 18:40 và không tạo hai kết quả |
| D2 10:30 | `LG-B-02` giao `K-B`, POD-B hợp lệ; thu 200.000 đồng | `K-B` | Kết thúc phiên giao của `K-B` |
| D2 13:00 | Bảng kê tiền ghi thu 600.000 đồng, quỹ thực nhận 590.000 đồng | Hai khoản thu | Mở chênh lệch thiếu nộp 10.000 đồng, không sửa giờ giao |

### 7.3. Sản phẩm đầu ra: phiếu kết quả của từng đồng hồ

**Kiện K-A:** từ D1 09:00 đến D1 16:30 là 7 giờ 30 phút, toàn bộ nằm trong lịch. Không có lý do loại trừ của `K-A`. Kết quả 7 giờ 30 phút ≤ 8 giờ, còn 30 phút tại lúc hoàn tất. Hạn cơ sở là D1 17:00.

**Kiện K-B:**

| Thành phần tính | Thời lượng |
| --- | ---: |
| Trong lịch D1, từ 09:00 đến 18:00 | 9 giờ |
| Trong lịch D2, từ 08:00 đến 10:30 | 2 giờ 30 phút |
| Tổng trong lịch trước loại trừ | 11 giờ 30 phút |
| Hợp khoảng loại trừ D1 [12:00,15:00) và [14:00,16:00) | 4 giờ |
| Thời gian được tính | **7 giờ 30 phút** |
| Ngân sách còn lại khi hoàn tất | **30 phút** |

Tại D1 18:00, `K-B` đã sử dụng 3 giờ buổi sáng và 2 giờ sau 16:00, tổng 5 giờ. Còn 3 giờ được tính từ D2 08:00 nên hạn theo quy tắc sau loại trừ là **D2 11:00**. Giao D2 10:30 vẫn đúng hạn.

Khoảng thực tế từ D1 09:00 đến D2 10:30 dài 25 giờ 30 phút. Con số đó không mâu thuẫn với 7 giờ 30 phút được tính: 14 giờ ngoài lịch và 4 giờ loại trừ hợp lệ không được tính. Nếu cộng hai lý do tạm dừng thành 5 giờ, kết quả sai sẽ là 6 giờ 30 phút và hạn bị đẩy thừa một giờ.

Phiếu kết quả tối thiểu:

| Phiên đo | Đối tượng | Bắt đầu | Kết thúc đã xác minh | Đã tính | Kết quả | Căn cứ |
| --- | --- | --- | --- | --- | --- | --- |
| `CLK-A` | `K-A` | D1 09:00 | D1 16:30 | 7 giờ 30 phút | Hoàn tất đúng hạn | `BG-805`, `POD-A`, quy tắc v1 |
| `CLK-B` | `K-B` | D1 09:00 | D2 10:30 | 7 giờ 30 phút | Hoàn tất đúng hạn | `BG-805`, hai hồ sơ tạm dừng, `POD-B`, quy tắc v1 |

Ở cấp vận đơn, chỉ sau khi đủ kết quả của cả hai kiện mới có thể báo hoàn tất giao theo phạm vi này. Không lấy thời gian trung bình của hai kiện để che một kiện trễ trong một tình huống khác. Đồng thời không gộp hai kết quả giao đúng hạn thành kết luận “đã đối soát đủ COD”: chênh lệch 10.000 đồng vẫn đang mở.

### 7.4. Vì sao cần các quyết định thiết kế này?

1. **Đo theo từng kiện:** hai kiện cùng vận đơn có phạm vi ngoại lệ và bằng chứng kết thúc khác nhau. Tạm dừng `K-B` không làm hãng được miễn thời gian cho `K-A`.
2. **Lưu riêng lý do nhưng hợp nhất khoảng tính:** vẫn phân công được xử lý địa chỉ và cuộc hẹn, đồng thời không loại trừ hai lần phần 14:00–15:00.
3. **Tách xảy ra và ghi nhận:** POD-A đến máy chủ muộn không làm khách nhận hàng muộn hơn. Tuy vậy, trước khi nhận bằng chứng, hệ thống không được tự khẳng định đã giao.
4. **Tách nghĩa vụ hàng và tiền:** thiếu nộp phát sinh sau giao có chủ thể và căn cứ riêng; không được sửa POD để làm số liệu hàng khớp tiền.

**Trường hợp biên về báo cáo:** tại D1 17:00, nếu hệ thống chưa biết POD-A, một báo cáo theo thông tin đã nhận chỉ có thể ghi “chưa có bằng chứng kết thúc được tiếp nhận”. Khi nhận POD-A lúc 18:40 và xác minh hợp lệ, kết quả theo thời điểm sự việc được cập nhật là đã giao 16:30. Muốn tái dựng báo cáo đã phát hành lúc 17:00 phải giữ dấu vết cập nhật, không giả vờ hệ thống đã biết sự kiện từ đầu.

## 8. Nhật ký, sửa sai và trách nhiệm xác minh

Để kiểm được một kết quả tính, hồ sơ nghiệp vụ cần nối được ít nhất các nhóm sau:

| Nhóm dữ liệu | Nội dung cần truy được |
| --- | --- |
| Phạm vi | Mã phiên đo, loại nghĩa vụ, kiện/phần hàng, vận đơn và đơn liên quan |
| Điều kiện áp dụng | Mã dịch vụ, phiên bản quy tắc, lịch, múi giờ, ngân sách |
| Bắt đầu | Sự kiện nguồn, bên chấp nhận, mốc xảy ra, mốc hệ thống ghi nhận |
| Loại trừ | Mỗi hồ sơ lý do, bằng chứng, người duyệt, mốc hiệu lực, mốc kết thúc, người còn phải xử lý |
| Kết thúc | Kết quả nghĩa vụ, kiện và lần giao liên quan, POD/bằng chứng nhận hoàn hoặc căn cứ chấm dứt |
| Kết quả tính | Thời điểm chốt, tổng trong lịch, hợp khoảng loại trừ, thời gian được tính, phiên bản kết quả |
| Sửa sai | Điều gì bị sửa, căn cứ mới, người phê duyệt, kết quả trước/sau, báo cáo nào bị ảnh hưởng |

Nhật ký quét là nguồn bằng chứng quan trọng nhưng cần biết nó chứng minh thao tác gì. Quét nhãn để tra cứu khác với bên nhận xác nhận đã nhận giữ. Bản tin “giao thành công” nhưng không xác định được kiện và lần giao chưa đủ để chốt mọi đồng hồ.

### 8.1. Quét trùng và dữ liệu đến sai thứ tự

- Cùng sự kiện bắt đầu được gửi lại: giữ một lần bắt đầu có hiệu lực; lưu dấu vết tiếp nhận nếu cần.
- Sự kiện “đang giao” xảy ra trước POD nhưng đến sau: bổ sung lịch sử, không tự mở lại đồng hồ đã kết thúc.
- Hai mã sự kiện khác nhau cùng tham chiếu một POD: cần đối chiếu phạm vi bằng chứng; không mặc định là hai lần giao chỉ vì có hai mã bản tin.
- Sự kiện chạy tiếp đến trước hồ sơ tạm dừng: giữ trạng thái cần đối chiếu theo chuỗi nghiệp vụ; khi đủ căn cứ mới tái dựng khoảng, không suy thứ tự từ giờ máy chủ nhận.

### 8.2. Thiếu hoặc mâu thuẫn bằng chứng

Một thiết bị khai đã giao lúc 14:00 nhưng bằng chứng bàn giao chặng cho thấy cùng kiện còn ở kho khác lúc 15:00 là xung đột. Không tự chọn mốc có lợi cho SLA, cũng không tự kết tội người nhập liệu. Mở hồ sơ xác minh, xác định người xử lý và giữ kết quả tính ở mức độ tin cậy phù hợp.

Nếu chỉ thiếu POD, không được tự tạm dừng đồng hồ giao để tránh trễ. Cần phân biệt “chưa chứng minh đã hoàn thành” với “được loại trừ thời gian”. Việc có một mốc chờ xác minh không tự cấp quyền loại trừ.

### 8.3. Điều chỉnh sau khi đã đóng

Khi một POD bị xác minh là gắn sai kiện, việc sửa không phải xóa dòng rồi nhập lại cho đẹp. Cần liên kết bản điều chỉnh với kết quả cũ, xác định bằng chứng nào bị hủy hiệu lực và tính lại theo quyền đã được chấp thuận. Nếu chưa có kết thúc hợp lệ thay thế, trạng thái kết quả phải phản ánh điều đó.

Tương tự, một khoảng tạm dừng bị rút phê duyệt có thể làm thay đổi thời gian tính và kết quả đúng hạn. Báo cáo điều chỉnh phải nói rõ kết quả nào được phát hành lại, thay vì thay số âm thầm trong báo cáo cũ.

## 9. Quy tắc nghiệm thu có thể đưa vào yêu cầu nghiệp vụ

| Mã | Đầu vào và hành động kiểm | Kết quả cần quan sát |
| --- | --- | --- |
| QT-01 | Chỉ có mã vận đơn và danh sách dự kiến, chưa có bằng chứng nhận theo dịch vụ | Đồng hồ nhận thực tế chưa bắt đầu; không tự tạo mốc nhận hàng |
| QT-02 | Hãng xác nhận hai trong ba kiện thuộc vận đơn, dịch vụ đo theo kiện | Chỉ hai phiên tương ứng bắt đầu, kiện còn lại có trạng thái riêng |
| QT-03 | Một yêu cầu tạm dừng chưa được phê duyệt | Chưa loại trừ thời gian; hiển thị yêu cầu chờ xử lý và người có quyền |
| QT-04 | Hai lý do hợp lệ của một kiện chồng nhau 1 giờ | Thời gian chồng chỉ bị loại trừ một lần, hai hồ sơ nguyên nhân vẫn truy được |
| QT-05 | Một trong hai lý do hết hiệu lực | Chưa chạy lại nếu lý do còn lại vẫn hiệu lực |
| QT-06 | Hết toàn bộ lý do tạm dừng | Chạy tiếp đúng phiên và giữ thời gian đã sử dụng, không cấp lại ngân sách |
| QT-07 | Một lần giao thất bại, mục tiêu là giao thành công | Đóng lần giao theo kết quả, không tự đóng hoặc bắt đầu lại đồng hồ giao |
| QT-08 | POD chỉ xác nhận một kiện, vận đơn có nhiều kiện | Chỉ đóng phạm vi được POD chứng minh; không kết luận cả vận đơn đã giao |
| QT-09 | POD hợp lệ xảy ra trước hạn nhưng về hệ thống sau hạn vì mất mạng | Lưu cả hai mốc; tính theo mốc đã xác minh và giữ dấu vết thay đổi báo cáo |
| QT-10 | Bản tin “đang giao” cũ đến sau POD | Không làm lùi trạng thái hoặc mở lại thời gian của kết quả đã chấp nhận |
| QT-11 | Bằng chứng kết thúc mâu thuẫn với chuỗi bàn giao | Có hồ sơ xác minh; không tự dùng mốc thuận lợi hay tự miễn thời gian |
| QT-12 | COD thiếu nộp trong khi đã có POD hợp lệ | Giữ kết quả giao; mở chênh lệch tiền và nghĩa vụ đối soát riêng |

Các quy tắc phải được gắn với cấu hình dịch vụ thật khi triển khai. Nếu dịch vụ thực tế dùng ngân sách 24 giờ liên tục, đo một lần giao đầu tiên hoặc chỉ nhận nguyên lô, phải thay tương ứng phạm vi và điều kiện; không bê nguyên kết quả mẫu của bài.

## Lỗi thường gặp và cách sửa

| Cách làm chưa đúng | Hệ quả vận hành | Cách sửa |
| --- | --- | --- |
| Tạo nhãn là bắt đầu mọi đồng hồ | Tính cả thời gian chủ hàng chưa bàn giao, hoặc che khoảng phản hồi cần đo riêng | Xác định từng nghĩa vụ và sự kiện bắt đầu theo bằng chứng |
| Gắn tạm dừng ở đầu vận đơn rồi áp cho tất cả kiện | Kiện không bị ảnh hưởng cũng được loại trừ, báo đúng hạn giả | Ghi rõ phạm vi kiện/phần hàng và cách tổng hợp |
| Dùng trạng thái “ngoại lệ” làm điều kiện loại trừ chung | Sự cố nội bộ hoặc thiếu bằng chứng đều được miễn thời gian | Có danh mục lý do được phép, điều kiện và quyền duyệt |
| Cộng các khoảng tạm dừng độc lập mà không xét chồng | Trừ quá nhiều thời gian, kéo dài hạn sai | Tính hợp khoảng trong lịch cho từng phiên đo |
| Đóng một lý do là chạy lại ngay | Tính thời gian khi lý do khác vẫn hiệu lực | Chỉ chạy tiếp khi không còn điều kiện loại trừ có hiệu lực |
| Tạo lần giao mới là làm lại từ đầu | Mỗi lần thất bại lại được cấp ngân sách mới | Giữ đồng hồ nghĩa vụ, liên kết nhiều lần thực hiện |
| Dùng giờ nhận bản tin làm giờ hoàn tất | Mất mạng biến giao đúng hạn thành trễ, hoặc dữ liệu cũ làm lùi kết quả | Lưu mốc xảy ra và tiếp nhận; xác minh trước khi áp hiệu lực |
| Đóng đồng hồ đồng nghĩa đạt SLA và đủ COD | Hủy/hoàn bị tính như giao thành công; tiền thiếu không còn đầu mối | Lưu loại kết quả, cách tính tỷ lệ và nghĩa vụ tiền tách biệt |

## Bài thực hành

Các bài độc lập; không cộng dữ kiện của bài này vào tình huống mẫu hoặc bài khác. Dùng UTC+07:00, khoảng [bắt đầu,kết thúc), không làm tròn giữa các đoạn.

### Bài 1. Hai lý do tạm dừng trong cùng lịch

Kiện `K-11` bắt đầu đồng hồ giao lúc 09:00, ngân sách 6 giờ, lịch cùng ngày 08:00–18:00. Có hai khoảng loại trừ được duyệt: 11:00–13:00 và 12:00–14:00. POD hợp lệ lúc 17:00.

Yêu cầu: tính tổng thời gian trong lịch, khoảng loại trừ thực sự, thời gian được tính và kết quả. Giải thích đồng hồ có chạy lại lúc 13:00 không.

### Bài 2. Lần giao thất bại và điều kiện kết thúc

Kiện `K-22` bắt đầu lúc D1 10:00, ngân sách 5 giờ trong lịch 08:00–18:00. Lần giao đầu thất bại lúc 14:00 vì khách vắng; theo chính sách không phát sinh tạm dừng từ lý do này. Lần giao thứ hai thành công lúc 16:00 cùng ngày, POD hợp lệ. Hệ thống hiện bắt đầu một đồng hồ 5 giờ mới ở lần thứ hai.

Yêu cầu: chỉ ra sai sót, tính kết quả đúng và viết hai tiêu chí nghiệm thu để ngăn lỗi lặp lại. Không thay đổi giả định mục tiêu là giao thành công.

### Bài 3. Bằng chứng về muộn và dòng tiền không khớp

Vận đơn `VD-33` gồm `K-X` và `K-Y`; hai đồng hồ giao bắt đầu D1 08:00, ngân sách 8 giờ liên tục, không tạm dừng. `K-X` có POD xảy ra lúc 15:30 nhưng máy chủ nhận lúc 17:00 do mất mạng. `K-Y` chưa có POD tại mốc chốt 17:05. Nhật ký có hai bản tải cùng POD-X và một bản “đang giao” xảy ra 14:00 nhưng đến máy chủ 17:05. COD của X là 250.000 đồng, thu đủ; bảng kê nộp sau đó mới xác nhận 240.000 đồng.

Yêu cầu: lập bảng kết quả từng kiện tại mốc chốt 17:05 sau khi đã xác minh POD-X; nêu kết luận được phép ở cấp vận đơn, cách xử lý bản tin muộn và hồ sơ tiền cần mở. Tách báo cáo “thông tin hệ thống biết lúc 16:00” khỏi kết quả tính lại sau nhận POD.

### Bài 4. Tạm dừng qua đêm và điều chỉnh một phê duyệt

Kiện `K-44` bắt đầu D1 16:00, ngân sách 4 giờ theo lịch 08:00–18:00 cho cả D1 và D2. Một yêu cầu giữ hàng có bằng chứng được điều phối phê duyệt: hiệu lực D1 17:00 đến D2 09:00. Một yêu cầu khác xin loại trừ D2 09:30–10:30 bị từ chối; theo chính sách, yêu cầu bị từ chối không làm giảm thời gian tính. Kiện có POD hợp lệ lúc D2 11:00.

Sau khi báo cáo đã phát hành, người có thẩm quyền xác minh rằng hồ sơ phê duyệt thứ nhất gắn nhầm kiện và rút toàn bộ hiệu lực của nó đối với `K-44`. Không có khoảng loại trừ thay thế; giữ nguyên mốc nhận và POD. Đây là nhánh điều chỉnh sau báo cáo, không sửa dữ kiện đầu vào của lần tính ban đầu.

Yêu cầu: lập bảng kết quả trước và sau điều chỉnh, gồm tổng trong lịch, thời gian loại trừ hợp lệ, thời gian được tính, hạn và kết quả. Đề xuất ba tiêu chí nghiệm thu cho phần giao giữa lịch đo và khoảng giữ hàng, yêu cầu bị từ chối, và lịch sử sửa kết quả; nêu người cần xử lý khi việc rút phê duyệt làm đổi kết luận đúng hạn.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

1. **Hai lý do chồng nhau:** từ 09:00 đến 17:00 có 8 giờ trong lịch; hợp khoảng 11:00–14:00 là 3 giờ, không phải 4 giờ. Thời gian được tính là **5 giờ**, trong ngân sách 6 giờ, còn 1 giờ lúc giao. Lúc 13:00 lý do thứ hai còn hiệu lực nên chưa chạy lại. Mỗi phút chỉ được loại trừ một lần dù hai hồ sơ nguyên nhân đều được lưu.

2. **Không reset khi giao lại:** từ 10:00 đến 16:00 có **6 giờ** được tính, hạn 15:00, giao trễ **1 giờ**. Khách vắng chỉ kết thúc lần thực hiện lúc 14:00 và theo đề không được loại trừ. Hai tiêu chí nghiệm thu: (a) khi ghi lần đầu thất bại, phiên giao vẫn giữ mốc 10:00 và không được cấp lại ngân sách; (b) khi ghi POD lần hai lúc 16:00, kết quả phải liên kết cùng phiên, tính đủ 6 giờ và ghi trễ 1 giờ. Như vậy số lần giao tăng nhưng nghĩa vụ được đo không bị thay thế.

3. **Kết quả hàng tại mốc chốt và đối soát tiền về sau:** bảng dưới áp dụng sau khi đã nhận và xác minh POD-X, theo mốc chốt 17:05.

   | Phạm vi | Kết quả thời gian | Phần việc còn mở |
   | --- | --- | --- |
   | `K-X` | Kết thúc 15:30, đã tính 7 giờ 30 phút, đúng hạn 16:00 | Không mở lại chỉ vì bản “đang giao” cũ tới 17:05 |
   | `K-Y` | Chưa có kết thúc; đã tính 9 giờ 05 phút tại 17:05 | Vượt ngân sách 1 giờ 05 phút; tiếp tục giao hoặc xác minh căn cứ mới |
   | `VD-33` | Chưa hoàn tất giao trong phạm vi hai kiện | Không đóng toàn vận đơn theo POD-X |

   Hai bản tải cùng POD chỉ ghi một kết quả và một khoản thu hợp lệ. Bản “đang giao” xảy ra 14:00 được nối vào lịch sử, không làm lùi trạng thái X. Báo cáo theo thông tin biết lúc 16:00 chưa nhận POD-X nên không được khẳng định hệ thống đã biết X hoàn tất; báo cáo điều chỉnh phải nối được với phiên bản đó. Khi bảng kê nộp sau này được xác nhận, mở hồ sơ chênh lệch **250.000 − 240.000 = 10.000 đồng** với bên có nghĩa vụ nộp và chứng từ đối soát. Đề không cho giờ tiếp nhận bảng kê, nên không đưa kết luận thiếu nộp vào báo cáo 17:05 nếu chưa có bằng chứng vào lúc ấy; cũng không sửa POD hay số tiền khách thực trả để làm khớp quỹ.

4. **Giao giữa lịch và khoảng giữ hàng:** tổng thời gian trong lịch từ D1 16:00 đến D2 11:00 là **2 + 3 = 5 giờ**. Khoảng giữ D1 17:00–D2 09:00 dài 16 giờ thực tế nhưng chỉ giao với lịch ở D1 17:00–18:00 và D2 08:00–09:00, tổng **2 giờ** được loại trừ trong lần tính ban đầu. Khoảng bị từ chối không được trừ trong cả hai lần tính.

   | Phiên bản kết quả | Tổng trong lịch | Loại trừ hợp lệ trong lịch | Đã tính khi có POD | Hạn theo quy tắc | Kết luận |
   | --- | ---: | ---: | ---: | --- | --- |
   | Trước rút phê duyệt | 5 giờ | 2 giờ | 3 giờ | D2 12:00 | Đúng hạn, còn 1 giờ |
   | Sau xác minh gắn nhầm kiện | 5 giờ | 0 giờ | 5 giờ | D2 10:00 | Trễ 1 giờ |

   Ba tiêu chí nghiệm thu: (a) khoảng giữ qua đêm chỉ loại trừ phần trong lịch, không trừ thêm giờ vốn đã ngoài lịch; (b) hồ sơ D2 09:30–10:30 bị từ chối vẫn truy được nhưng không làm thay đổi thời gian tính; (c) khi rút hiệu lực vì gắn nhầm kiện, lưu người duyệt, căn cứ, kết quả cũ/mới và báo cáo bị ảnh hưởng, không xóa bản đã phát hành. Điều phối có thẩm quyền xác minh phạm vi phê duyệt, còn người phụ trách báo cáo dịch vụ xử lý phát hành kết quả điều chỉnh và đầu mối liên quan theo quy trình. POD vẫn kết thúc lúc D2 11:00; không sửa giờ giao để bảo vệ kết luận cũ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng một lần quét nhận hàng có thể bắt đầu đồng hồ giao nhưng chưa đủ bắt đầu một nghĩa vụ chuyển hoàn?
2. Một kiện đang ở trạng thái “ngoại lệ” có tự được loại trừ thời gian không? Cần thêm căn cứ gì?
3. Hai lý do tạm dừng chồng nhau có làm tăng thời gian được loại trừ bằng tổng riêng của hai lý do không?
4. Vì sao phải giữ thời điểm xảy ra POD và thời điểm hệ thống tiếp nhận như hai mốc khác nhau?
5. Khi chỉ một trong ba kiện có POD, có thể đóng cả vận đơn hoặc dùng kết quả trung bình để kết luận mọi kiện đúng hạn không?
6. Nếu sau giao quỹ nhận thiếu COD, đồng hồ giao phải thay đổi ra sao và cần mở hồ sơ nào?

<details>
<summary>Đáp án gợi ý cho sáu câu tự kiểm tra</summary>

1. **Mỗi đồng hồ đo một nghĩa vụ với điều kiện riêng.** Quét nhận chỉ bắt đầu giao khi đúng phạm vi nhận dịch vụ và đủ căn cứ đã thỏa thuận. Chuyển hoàn có thể cần quyết định hoàn có hiệu lực hoặc sự kiện nhận chặng hoàn, nên không được tái dùng mốc chỉ vì cùng mã kiện.
2. **Không tự loại trừ.** Cần lý do thuộc chính sách, phạm vi kiện, bằng chứng, người có quyền chấp thuận và các mốc hiệu lực/kết thúc. “Ngoại lệ” chỉ mô tả vấn đề vận hành; sự cố nội bộ có thể giải thích trễ nhưng vẫn phải tính thời gian.
3. **Không, phải lấy hợp các khoảng rồi xét phần trong lịch.** Phần chồng chỉ tính là một khoảng không tính, trong khi hai hồ sơ nguyên nhân vẫn được giữ để biết ai phải làm gì. Đóng một lý do chưa làm chạy tiếp nếu lý do khác còn hiệu lực.
4. **Để vừa đánh giá sự việc vừa tái dựng thông tin đã biết.** POD hợp lệ tới muộn có thể chứng minh khách đã nhận trước hạn; báo cáo cũ vẫn cần thể hiện lúc đó chưa nhận căn cứ. Nhập hai mốc thành một sẽ biến mất mạng thành trễ giả hoặc làm lịch sử báo cáo sai.
5. **Không trong chính sách đo theo kiện của bài.** POD chỉ đóng phần được bằng chứng xác nhận; hai kiện còn lại vẫn mở. Trung bình có thể che kiện vượt hạn, nên quy tắc tổng hợp phải giữ kết quả và phạm vi của từng nghĩa vụ.
6. **Giữ kết quả giao nếu POD vẫn hợp lệ.** Mở hồ sơ đối soát số thực thu, số đã nộp, bên phải bàn giao tiền và chứng từ liên quan. Một khoản thiếu nộp không tự phủ nhận khách đã nhận hàng, cũng không cho phép sửa số khách đã trả.

</details>

## Checklist nghiệm thu

- [ ] Mỗi phiên đo chỉ rõ nghĩa vụ, kiện/phần hàng, ngân sách và cách tổng hợp lên vận đơn.
- [ ] Mốc bắt đầu truy được sự kiện nhận có hiệu lực; nhãn và danh sách dự kiến không được coi là nhận hàng thực tế.
- [ ] Lịch, múi giờ, quy ước biên và phiên bản dịch vụ đủ rõ để người khác tính lại cùng kết quả.
- [ ] Mỗi khoảng loại trừ có lý do được phép, phạm vi, bằng chứng, người duyệt và mốc hết hiệu lực.
- [ ] Hai lý do chồng nhau chỉ loại trừ một lần phần giao với lịch; giờ ngoài lịch không bị trừ lặp.
- [ ] Chạy tiếp giữ thời gian đã dùng; tạo lần giao mới không cấp lại ngân sách của cùng nghĩa vụ.
- [ ] POD xác nhận đúng kiện và lần giao; nhận một phần không đóng đồng hồ của phần hàng khác.
- [ ] Bản tin trùng hoặc đến sai thứ tự không nhân phiên, lùi kết quả hay mở lại đồng hồ đã kết thúc hợp lệ.
- [ ] Hồ sơ sửa sai giữ căn cứ, thẩm quyền, kết quả cũ/mới và báo cáo cần điều chỉnh.
- [ ] Kết quả giao và kết quả thu/nộp COD có bằng chứng cùng đầu mối xử lý riêng; thiếu tiền không sửa giờ POD.

## Ghi nhớ khi chốt đồng hồ với đơn vị vận hành

Hãy bắt đầu từ một kiện thật và yêu cầu người vận hành chỉ ra: ai đã nhận phần hàng, bằng chứng ở đâu, lúc nào nghĩa vụ bắt đầu, ai có quyền loại trừ thời gian và ai xác nhận nghĩa vụ đã hoàn tất. Sau đó thử các tình huống khó: nhận một phần, hai lý do chồng nhau, giao lại, POD về muộn và thiếu tiền nộp.

Một kết quả đo tốt không chỉ có số giờ đúng. Nó phải giải thích được **vì sao từng phút được tính hoặc không tính**, kết luận đang áp dụng cho phạm vi nào và điều gì còn đang chờ bằng chứng. Tách lịch đo, ngoại lệ nghiệp vụ, kết quả giao và nghĩa vụ tiền sẽ giúp tránh cả việc đánh trễ sai lẫn việc báo đúng hạn giả.

## Tài liệu tham khảo

- [GS1 — EPCIS and CBV Linked Data Model: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tra cứu các trường sự kiện, đặc biệt thời điểm sự việc, thời điểm ghi nhận và liên kết thông tin; không suy điều khoản SLA hay COD của doanh nghiệp từ chuẩn sự kiện.
- [UNECE — White Paper on Integrated Track and Trace for Multimodal Transportation](https://unece.org/info/Trade/CEFACT/pub/364129): tham khảo nhu cầu nối nhận diện và lịch sử theo dõi xuyên các bên trong chuỗi vận chuyển; các quy tắc đồng hồ của ví dụ là mô hình học tập riêng.
- [DHL Việt Nam — What is On-Demand Delivery?](https://www.dhl.com/discover/en-vn/small-business-advice/starting-a-business/what-is-on-demand-delivery): tham khảo một ví dụ thực tế về lựa chọn lịch/điểm nhận và thông tin dự kiến giao. Không suy rằng lựa chọn của khách tự động dừng mọi đồng hồ hoặc áp dụng giống nhau ở mọi dịch vụ.
