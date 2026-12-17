# Thông báo hàng sẵn sàng nhận và thời hạn lưu tại điểm

> **Trọng tâm bài học:** Xác định thời điểm một kiện thực sự được phép nhận, nội dung thông báo và hạn lưu có thể kiểm chứng tại điểm. **Nguyên tắc cốt lõi:** Chỉ mời khách đến khi đủ điều kiện giao; mỗi quyết định nhận, gia hạn hoặc chuyển hoàn phải dựa trên phạm vi kiện, phiên bản hạn hiện hành và bằng chứng bàn giao, không dựa riêng vào một lượt quét hay kết quả gửi tin.

## Mục tiêu học tập

1. Phân biệt thời gian chiếm chỗ, quyền đến nhận và trạng thái thông báo ở cấp kiện, vận đơn và lần nhận.
2. Thiết kế cổng kiểm tra sẵn sàng, phạm vi thông báo và nghĩa vụ COD khi cho nhận từng phần.
3. Tính hạn gốc, hạn hiện hành và ranh giới nhận hàng theo lịch điểm, múi giờ và quyết định gia hạn.
4. Kiểm chứng nhật ký để xử lý quét trùng, phản hồi sai thứ tự, gửi lỗi và lượt giao ngoại tuyến chưa đồng bộ.
5. Viết quy tắc và tiêu chí nghiệm thu ngăn hoàn nhầm hàng đã nhận hoặc che giấu chênh lệch COD.

Một kiện đã đến điểm nhận không đồng nghĩa người nhận có thể đến lấy ngay. Kiện có thể còn trong túi chưa mở, chưa đối chiếu bảng kê, chưa được xếp vào vị trí lấy hàng hoặc đang vướng thông tin thu hộ. Nếu gửi thông báo quá sớm, người nhận đến nhưng nhân viên không tìm thấy hàng hoặc chưa đủ điều kiện giao. Ngược lại, thông báo chậm nhưng vẫn áp dụng hạn lưu cũ có thể khiến khách mất cơ hội nhận hàng.

Phân tích nghiệp vụ này phải nối được ba việc: xác nhận khả năng giao thực tế tại điểm, truyền đạt đúng điều kiện nhận hàng và kiểm soát mốc hết hạn lưu. Mục tiêu không chỉ là “gửi được tin nhắn”, mà là giao đúng kiện cho đúng người, thu đúng tiền và xác định rõ ai chịu trách nhiệm khi khách chưa nhận được thông tin hoặc hàng phải chuyển hoàn.

Các khoảng thời gian, số tiền và giới hạn trong bài là quy tắc minh họa của một dịch vụ giả định, không phải chuẩn chung của ngành. Khi áp dụng, cần xác nhận lại theo hợp đồng dịch vụ, loại điểm và chính sách vận hành thực tế. Các ví dụ chỉ sử dụng hàng hóa thông thường được phép lưu và giao tại điểm.

## 1. Xác định đúng đối tượng được thông báo và tính hạn

### 1.1. Đơn hàng, vận đơn, kiện hàng và lần nhận tại điểm

| Đối tượng | Vai trò trong nghiệp vụ | Không được suy diễn |
|---|---|---|
| Đơn hàng | Giao dịch mua bán hoặc yêu cầu gửi hàng của chủ hàng | Một đơn hàng không nhất thiết chỉ có một vận đơn hoặc một hạn nhận |
| Vận đơn | Đối tượng quản lý dịch vụ vận chuyển, người nhận, điểm đến và nghĩa vụ liên quan | Một vận đơn có thể gồm nhiều kiện; quét một kiện không xác nhận toàn bộ vận đơn đã sẵn sàng |
| Kiện hàng | Đơn vị vật lý được quét, tiếp nhận, xếp vị trí và bàn giao | Một kiện có mặt tại điểm chưa chắc đã được phép giao |
| Lần nhận tại điểm | Một lần người nhận hoặc người được ủy quyền đến làm thủ tục, có kết quả riêng | Đến hỏi, xác thực thất bại hoặc từ chối trả tiền không phải là giao thành công |
| Thông báo | Một thông điệp và các lần gửi qua từng kênh | Nhiều lần gửi lại không tạo thêm kiện và không tự tạo thêm thời hạn lưu |

Một đơn hàng có thể được tách thành hai vận đơn, đi đến hai điểm khác nhau. Một vận đơn cũng có thể gồm hai kiện đến lệch ngày. Vì vậy, nội dung “đơn hàng đã sẵn sàng” phải dựa trên phạm vi hàng thật sự được phép lấy, không chỉ dựa vào mã đơn hàng xuất hiện trên một lượt quét.

Đơn vị tính hạn phải được quyết định trước:

- **Theo kiện:** từng kiện có thời điểm đủ điều kiện và hạn lưu riêng; phù hợp khi được phép nhận từng phần và nghĩa vụ thu hộ đã được phân bổ rõ.
- **Theo nhóm kiện của vận đơn:** chỉ mở quyền nhận khi nhóm cần giao đã đủ; cần một mốc tính hạn chung theo chính sách đã chốt.
- **Theo ngăn tủ hoặc lượt đặt chỗ:** thời hạn còn phụ thuộc quyền sử dụng ngăn, mã mở và khả năng vận hành thiết bị. Không lấy quy tắc này áp thẳng cho điểm có nhân viên.

Trong phần tình huống của bài, điểm có nhân viên quản lý hạn theo từng kiện và cho phép nhận từng phần. Nếu dịch vụ bắt buộc giao đủ bộ, không được dùng nguyên quy tắc đó.

### 1.2. Hai loại đồng hồ cần tách biệt

**Thời gian chiếm chỗ thực tế** bắt đầu khi điểm tiếp nhận trách nhiệm đối với kiện theo bằng chứng bàn giao. Nó phản ánh tồn kho, công suất và trách nhiệm bảo quản.

**Thời gian khách được quyền đến nhận** bắt đầu theo quy tắc dịch vụ đã chọn, chẳng hạn khi kiện đủ điều kiện giao và thông báo đã được hệ thống tiếp nhận để gửi. Nó phản ánh cơ hội nhận hàng đã cam kết với khách.

Một kiện có thể chiếm chỗ từ sáng nhưng đến chiều mới được phép giao. Không được che giấu khoảng chờ xử lý này bằng cách chỉ báo cáo thời gian từ lúc gửi thông báo. Ngược lại, không được mặc nhiên trừ khoảng chờ xử lý nội bộ vào thời gian nhận hàng của khách.

## 2. Điều kiện để công bố “sẵn sàng nhận”

### 2.1. Cổng kiểm tra trước thông báo

Một sự kiện quét “đến điểm” chỉ là một bằng chứng đầu vào. Quyết định sẵn sàng cần thỏa đồng thời các điều kiện của dịch vụ:

1. **Đúng hàng, đúng điểm:** mã kiện thuộc bảng kê bàn giao phù hợp, không phải hàng bị chuyển nhầm điểm.
2. **Đã nhận trách nhiệm:** có xác nhận nhận kiện giữa bên giao trung chuyển và điểm nhận; thiếu hụt hoặc hư hỏng đã được xử lý theo quy trình ngoại lệ.
3. **Tìm và lấy được hàng:** kiện có vị trí lưu xác định, nhân viên được phép tiếp cận; với tủ nhận hàng, kiện đã nằm đúng ngăn và ngăn hoạt động.
4. **Đủ phạm vi giao:** đủ nhóm kiện bắt buộc hoặc có chính sách cho phép giao từng phần.
5. **Đủ điều kiện đối soát:** nghĩa vụ COD, phí và phương thức thanh toán áp dụng đã rõ; không có chặn giao còn hiệu lực.
6. **Có cách xác thực người nhận:** phương thức nhận hàng đã được cấu hình và thông tin liên hệ cần thiết đã được kiểm tra theo quy trình.
7. **Điểm có khả năng phục vụ:** địa chỉ, giờ mở cửa và lịch đóng cửa ngoại lệ đã được biết; không gửi lời mời đến nhận ngay khi điểm đang ngừng hoạt động.
8. **Tính được hạn nhận hợp lệ:** có phiên bản chính sách và lịch phục vụ để xác định thời điểm hết hạn, không để thông báo thiếu hạn hoặc hiển thị hạn trong quá khứ.

“Đủ điều kiện đối soát” không có nghĩa COD đã thu. Nó nghĩa nhân viên biết phải thu bao nhiêu, thu cho đối tượng nào và trường hợp nào không được giao. Không dùng số COD còn lại trên màn hình làm bằng chứng tiền đã vào quỹ.

### 2.2. Sự kiện nào tạo ra quyền thông báo?

Có thể thiết kế sự kiện nghiệp vụ `READY_FOR_PICKUP` sau khi các điều kiện trên đạt yêu cầu. Sự kiện cần nêu rõ mã kiện hoặc nhóm kiện, điểm nhận, thời điểm hiệu lực, nguồn xác nhận và phiên bản hạn nhận.

Không nên để từng kênh SMS, ứng dụng và email tự suy diễn “sẵn sàng” từ các lượt quét khác nhau. Nếu không, SMS có thể mời khách tới trong khi ứng dụng vẫn báo đang phân loại.

Luồng điển hình:

```mermaid
flowchart TD
    A["Bàn giao vào điểm"] --> B["Đối chiếu bảng kê và nhận trách nhiệm"]
    B --> C["Xếp vị trí và kiểm tra điều kiện giao"]
    C --> D{"Đủ phạm vi kiện, COD và khả năng phục vụ?"}
    D -->|Chưa đủ| E["Giữ chặn giao và phân công xử lý ngoại lệ"]
    E --> C
    D -->|Đủ| F["Ghi sẵn sàng và phiên bản hạn"]
    F --> G["Tạo yêu cầu thông báo đúng phạm vi"]
    G --> H["Theo dõi kết quả gửi và nhắc hạn"]
    F --> I["Xác thực, thu tiền và bàn giao trong hạn"]
    H --> I
    H --> J["Rà soát hết hạn nếu chưa nhận"]
```

Thông báo không phải điều kiện duy nhất của việc giao hàng. Ví dụ, khách xem trạng thái trong ứng dụng và đến nhận trước khi SMS được phát thành công vẫn có thể được giao nếu kiện đủ điều kiện, còn quyền nhận, xác thực và thanh toán đều hợp lệ.

### 2.3. Hàng nhiều kiện và nhận từng phần

Cần thống nhất một trong các cách vận hành, không pha trộn tùy nhân viên:

- **Chỉ giao đủ bộ:** các kiện đã đến được giữ ở trạng thái chờ đủ; chưa thông báo rằng cả vận đơn sẵn sàng. Tuổi tồn của các kiện đến trước vẫn được theo dõi để xử lý thiếu kiện.
- **Cho nhận từng phần:** thông báo liệt kê số kiện sẵn sàng và số kiện chưa sẵn sàng, nêu rõ nghĩa vụ thanh toán tương ứng. Khách nhận một phần không đóng toàn bộ vận đơn.
- **Tách nhóm giao được:** một số kiện phải giao cùng nhau, các nhóm khác có thể nhận riêng. Quy tắc sẵn sàng và hạn áp dụng ở cấp nhóm đã xác định.

Nếu COD chỉ có một tổng tiền cho toàn bộ vận đơn mà chưa có quy tắc thu khi nhận từng phần, hệ thống không được tự chia đều theo số kiện. Cần chặn nhận từng phần hoặc có phân bổ được bên có thẩm quyền chấp thuận trước khi mở quyền giao.

## 3. Thiết kế thời hạn lưu sao cho tính được và giải thích được

### 3.1. Các thành phần của một chính sách hạn lưu

Một câu như “giữ hàng ba ngày” chưa đủ để triển khai. Tối thiểu phải xác định:

| Thành phần | Câu hỏi cần chốt |
|---|---|
| Đơn vị áp dụng | Theo kiện, nhóm kiện, vận đơn hay lượt sử dụng ngăn? |
| Mốc bắt đầu | Đến điểm, đủ điều kiện giao, yêu cầu gửi được tiếp nhận hay thông báo được phát thành công? |
| Cách đếm | Đủ số giờ liên tục, ngày lịch hay ngày phục vụ của điểm? |
| Giờ chốt | Hết một khoảng thời gian chính xác hay vào giờ đóng cửa của một ngày xác định? |
| Múi giờ | Dùng múi giờ của điểm nhận nào khi hiển thị và so sánh? |
| Ngày nghỉ | Ngày đóng cửa có được tính không; hạn rơi vào ngày nghỉ được dời ra sao? |
| Điều chỉnh | Sự cố tại điểm, gia hạn được duyệt, chuyển điểm hoặc thu hồi thông báo có tác động gì? |
| Ranh giới | Đúng thời điểm hết hạn còn được nhận không; sự kiện nào chứng minh đã nhận trước hạn? |
| Hết hạn | Chặn nhận ngay, đưa vào rà soát hay cho phép ngoại lệ có phê duyệt? |

Nếu chọn ngày lịch, không được hiện thực thành cách cộng một số ngày làm việc. Nếu chọn số giờ thực tế, cũng không nên dùng một giờ chốt theo ngày mà không công bố thay đổi đó.

### 3.2. Quy tắc mẫu của điểm có nhân viên

Giả sử một dịch vụ chọn chính sách sau:

- Điểm mở từ 08:00 đến 18:00 hằng ngày theo giờ địa phương, trừ lịch đóng cửa đã công bố.
- `t_ready` là thời điểm kiện lần đầu đủ điều kiện giao, được điểm xác nhận hợp lệ.
- Hạn gốc là 18:00 của ngày địa phương cách ngày của `t_ready` ba ngày lịch. Đây **không phải** cam kết đúng 72 giờ.
- Nếu ngày hạn là ngày điểm đóng cửa, hạn chuyển đến 18:00 của ngày phục vụ kế tiếp.
- Quyền nhận thông thường hợp lệ khi thời điểm hoàn tất bàn giao **nhỏ hơn** hạn đang có hiệu lực. Từ đúng mốc hạn trở đi cần xử lý theo nhánh hết hạn hoặc ngoại lệ được duyệt.
- Gửi lại tin, quét lại cùng kiện hoặc khách chỉ đến hỏi không làm đổi `t_ready` và hạn gốc.
- Gia hạn phải có người duyệt, lý do, hạn mới và phiên bản mới. Trong ví dụ, chỉ được duyệt một lần trước hạn hiện hành, tối đa thêm hai ngày lịch, có xét công suất điểm.

Với kiện sẵn sàng lúc 09:10 ngày 12/05/2026, hạn gốc là 18:00 ngày 15/05/2026, nếu ngày đó điểm mở cửa. Kiện sẵn sàng lúc 17:50 cùng ngày cũng có hạn này. Khoảng thời gian thực tế khách có thể nhận khác nhau; nếu dịch vụ muốn bảo đảm đủ 72 giờ, phải chọn một công thức khác và xử lý giờ đóng cửa tương ứng.

Không gửi lời mời nhận “ngay hôm nay” khi điểm đã đóng cửa. Nếu hoàn tất xử lý sau giờ phục vụ, thông báo phải nêu lần mở cửa tiếp theo; mốc bắt đầu quyền nhận và cách tính hạn trong trường hợp này phải được chính sách quy định riêng.

### 3.3. Hạn gốc, hạn hiện hành và phiên bản

Nên giữ riêng:

- `original_deadline`: hạn xác định lần đầu, phục vụ giải thích cam kết ban đầu.
- `current_deadline`: hạn thực tế đang được áp dụng.
- `deadline_version`: số phiên bản tăng khi một thay đổi có hiệu lực.
- Lý do thay đổi, người hoặc quy trình có thẩm quyền, thời điểm quyết định và thời điểm có hiệu lực.

Không ghi đè hạn cũ rồi mất dấu vì sao thay đổi. Tin nhắc hạn, thao tác nhận và tác vụ hết hạn đều phải kiểm tra phiên bản hiện hành trước khi thực hiện. Một tác vụ đã xếp hàng từ trước khi gia hạn không được tiếp tục chuyển hoàn theo hạn cũ.

Thay đổi chính sách cho dịch vụ mới không mặc nhiên rút ngắn hạn của hàng đã được thông báo. Cần xác định phạm vi áp dụng và phương án bảo toàn cam kết cho từng nhóm hàng đang lưu.

### 3.4. Gửi lỗi và đóng cửa đột xuất

Thông báo lỗi không có một cách xử lý đúng cho mọi dịch vụ. Có thể chọn tính hạn từ lúc sẵn sàng kèm cam kết xử lý lỗi thông báo, hoặc bắt đầu quyền nhận khi có bằng chứng phát hợp lệ. Cả hai đều cần giới hạn xử lý để hàng không nằm vô thời hạn.

Với chính sách mẫu tính từ `t_ready`, gửi SMS lỗi không tự động đặt lại hạn. Hệ thống phải tạo ngoại lệ để sửa liên hệ hoặc chuyển kênh đã được phép, đồng thời đánh dấu cần rà soát trước quyết định chuyển hoàn. Người có thẩm quyền có thể gia hạn theo quy tắc xử lý sự cố, thay vì để lỗi kỹ thuật âm thầm làm khách mất thời gian nhận.

Nếu điểm đóng cửa đột xuất, cần xác định những kiện bị ảnh hưởng, quyết định dời hạn và cập nhật đồng loạt theo một lý do có thể truy vết. Không chỉ sửa tin nhắn hoặc chỉ sửa lịch mở cửa. Người nhận cần biết giờ phục vụ mới, hạn mới và có phải đi sang điểm khác hay không. Chuyển điểm còn đòi hỏi bàn giao trách nhiệm, không chỉ là đổi địa chỉ hiển thị.

## 4. Thông báo cần nói gì và cần được theo dõi thế nào?

### 4.1. Nội dung đủ để người nhận hành động

Thông báo sẵn sàng nên chứa:

- Đơn vị vận chuyển, mã tham chiếu dễ đối chiếu và phạm vi kiện đang có thể nhận.
- Tên điểm, địa chỉ chính xác, chỉ dẫn cần thiết và giờ phục vụ thực tế.
- Ngày, giờ và múi giờ của hạn nhận; tránh chỉ ghi “còn ba ngày”.
- Cách xác thực hoặc nhận ủy quyền; không công khai toàn bộ thông tin định danh trong thông báo.
- Số tiền cần thanh toán trong phạm vi nhận lần này, phương thức được hỗ trợ và phí nếu có theo chính sách đã công bố.
- Cách xin hỗ trợ, xin gia hạn hoặc thông báo không thể đến nhận.
- Hệ quả nghiệp vụ khi quá hạn, diễn đạt đúng: có thể “chuyển sang xử lý quá hạn”, không khẳng định “đã hoàn về người gửi” khi hàng vẫn ở điểm.

Ví dụ thông báo cho một kiện trong vận đơn hai kiện:

> Điểm nhận An Bình đã sẵn sàng giao kiện K1 của vận đơn VD-518. Kiện K2 chưa sẵn sàng. Nhận tại 25 Đường Số 3, từ 08:00 đến 18:00; hoàn tất nhận trước 18:00 ngày 15/05/2026, giờ Việt Nam. COD của K1: 260.000 đồng. Xác thực theo hướng dẫn trong ứng dụng. Liên hệ hỗ trợ nếu cần gia hạn.

Tên điểm và địa chỉ trên là dữ liệu giả định. Khi K2 sẵn sàng, thông báo tiếp theo chỉ mô tả thay đổi đó hoặc tổng hợp rõ tình trạng còn lại. Không gửi lại nguyên lời nhắc “hai kiện đang chờ” sau khi K1 đã được giao.

### 4.2. Tách trạng thái hàng khỏi trạng thái thông báo

| Trục theo dõi | Trạng thái minh họa | Ý nghĩa |
|---|---|---|
| Sẵn sàng của kiện | Chờ xử lý, sẵn sàng, đang bị chặn | Có thể giao hay chưa |
| Quyền nhận | Còn hạn, đã gia hạn, quá hạn, đang rà soát | Còn được giao theo quy tắc nào |
| Thực hiện nhận | Chưa nhận, đang xác thực, đã bàn giao | Tiến độ giao thực tế |
| Thông báo | Đã tạo, nhà cung cấp tiếp nhận, phát thành công, phát thất bại, chưa rõ kết quả | Tình trạng của một lần gửi |
| Dòng hoàn | Chưa yêu cầu, chờ phê duyệt, chờ lấy hoàn, đã bàn giao hoàn | Trách nhiệm và tiến độ hàng đi khỏi điểm |

Nhà cung cấp tiếp nhận một tin nhắn không chứng minh thiết bị người nhận đã nhận; phát thành công cũng không chứng minh người nhận đã đọc. Không gộp ba việc này thành một trạng thái “khách đã được thông báo” nếu quy tắc nghiệp vụ cần phân biệt chúng.

Trạng thái tổng hợp ở vận đơn phải được tính từ các kiện. Ví dụ K1 đã nhận, K2 còn hạn thì vận đơn là nhận một phần, không phải đã giao đủ và cũng không phải toàn bộ quá hạn.

### 4.3. Nhắc hạn, gửi lại và đổi kênh

Một lịch minh họa gồm thông báo lần đầu khi sẵn sàng, nhắc trước hạn 24 giờ và nhắc trong buổi phục vụ cuối. Trước mỗi lần gửi cần đọc lại:

1. Kiện có còn ở điểm, chưa giao và chưa bị hủy quyền nhận không?
2. Hạn và phiên bản nào đang có hiệu lực?
3. Người nhận, điểm nhận, số tiền và phạm vi hàng có thay đổi không?
4. Có lần gửi cùng mục đích đã được chấp nhận hoặc đang chờ kết quả không?
5. Kênh này có được phép sử dụng và còn phù hợp không?

Cần có giới hạn số lần thử và khoảng cách giữa các lần gửi. Khi nhà cung cấp chậm trả kết quả, không lập tức gửi qua mọi kênh rồi khiến khách nhận nhiều lời nhắc trái nhau. Ghi riêng yêu cầu gửi lại chủ động của khách và thử lại do lỗi kỹ thuật, nhưng cả hai đều không tự gia hạn.

Khi đổi số điện thoại, không chỉ sửa người nhận của tin nhắc. Cần kiểm tra thẩm quyền thay đổi, vô hiệu hóa thông tin xác thực cũ nếu cần và bảo đảm tin chưa gửi không tiếp tục dùng liên hệ đã bị thay thế.

## 5. Nhật ký, bằng chứng và xử lý sự kiện bất thường

### 5.1. Dữ liệu nghiệp vụ tối thiểu

| Nhóm | Dữ liệu cần lưu | Tác dụng |
|---|---|---|
| Định danh | Mã đơn liên quan, vận đơn, kiện hoặc nhóm giao, điểm nhận | Không đóng nhầm toàn bộ đơn khi nhận một phần |
| Tiếp nhận vật lý | Bảng kê vào điểm, số lượng nhận, vị trí, nhân viên và thời điểm | Xác định hàng đang do ai giữ |
| Sẵn sàng | Sự kiện nguồn, điều kiện kiểm tra, `t_ready`, chặn giao và lịch sử gỡ chặn | Giải thích vì sao được thông báo |
| Thời gian | Thời điểm nghiệp vụ xảy ra, thời điểm hệ thống nhận, múi giờ của điểm | Xử lý mất kết nối và cập nhật sai thứ tự |
| Hạn nhận | Hạn gốc, hạn hiện hành, phiên bản, chính sách, lịch điểm được áp dụng | Tính lại có căn cứ, không làm mất lịch sử |
| Thông báo | Mã thông điệp, mục đích, kênh, liên hệ đã che bớt, phiên bản nội dung, kết quả từng lần gửi | Truy vết khách đã được báo nội dung nào |
| Nhận hàng | Mã lần nhận, phạm vi kiện giao, xác thực, bằng chứng bàn giao, người thực hiện | Chứng minh hàng đã ra khỏi quyền giữ của điểm |
| Tiền | COD phải thu theo kiện hoặc nhóm, tiền thực thu, tham chiếu thanh toán, bảng kê đối soát | Phân biệt thu thiếu với giao thiếu |
| Ngoại lệ và hoàn | Lý do, người duyệt, quyết định, bảng kê ra điểm và bên nhận trách nhiệm | Không coi yêu cầu hoàn là hoàn tất hoàn |

Chỉ thu và hiển thị dữ liệu cá nhân cần cho giao nhận. Lịch sử truy cập, thời gian giữ bằng chứng và quyền xem phải được xác định theo chính sách bảo vệ dữ liệu của đơn vị. Nhân viên hỗ trợ không cần thấy toàn bộ mã nhận hàng chỉ để trả lời câu hỏi về hạn lưu.

### 5.2. Quét trùng và gửi trùng

Hai lượt quét cùng mã kiện không nhất thiết là hai sự kiện nghiệp vụ khác nhau. Cần phân biệt quét lặp do thiết bị gửi lại với thao tác chuyển vị trí lưu thật sự.

Quy tắc mong muốn:

- Gửi lại cùng sự kiện tiếp nhận hoặc sẵn sàng chỉ cập nhật một lần vào kết quả nghiệp vụ; giữ được dấu vết kỹ thuật phục vụ tra cứu.
- Chuyển vị trí nội bộ không tạo lại quyền nhận, không đặt lại hạn và không gửi lại thông báo lần đầu.
- Một yêu cầu gửi bị thử lại có cùng mã tham chiếu để tra cứu, tránh tạo nhiều thông điệp chỉ vì chưa nhận được phản hồi.
- Chỉ sự kiện làm thay đổi nội dung cần biết, như gia hạn hoặc đổi điểm hợp lệ, mới tạo mục đích thông báo mới.

Có thể xác định danh tính nghiệp vụ của thông báo bằng tổ hợp “kiện hoặc nhóm giao + mục đích + phiên bản hạn”. Đây là nguyên tắc chống lặp, không thay cho việc lưu từng lần gửi và kết quả thực tế.

### 5.3. Sự kiện sai thứ tự

Giả sử hệ thống đã nhận bằng chứng giao K1 hợp lệ, sau đó mới nhận bản tin sẵn sàng cũ bị chậm trên đường truyền. Không được đưa K1 từ đã bàn giao về sẵn sàng hay phát thêm tin mời tới lấy. Lịch sử vẫn lưu bản tin đến muộn, còn trạng thái hiện hành phải được đánh giá theo quan hệ nghiệp vụ và bằng chứng đã được xác nhận.

Tương tự, một phản hồi “phát thành công” đến sau khi đã gia hạn chỉ chứng minh kết quả của thông điệp cũ. Nó không được khôi phục hạn cũ. Màn hình cần giúp hỗ trợ viên thấy khách có thể đã nhận tin cũ, đồng thời biết hạn có hiệu lực hiện nay.

### 5.4. Mất kết nối tại điểm

Khả năng ghi nhận ngoại tuyến phải được chốt như một chính sách giao hàng, không phải tính năng tự do của thiết bị:

- Nếu không cho giao ngoại tuyến, nhân viên giữ hàng và hướng dẫn khách chờ hoặc quay lại; không để một bản ghi quét tạm trở thành bằng chứng giao.
- Nếu cho giao ngoại tuyến, cần xác định dữ liệu nào đã được lưu hợp lệ, thời gian tối đa được sử dụng, cách xác thực, phương thức thu tiền và kiện nào được phép giao.
- Ghi cả thời điểm bàn giao tại điểm và thời điểm đồng bộ. Thời gian do thiết bị tự khai không đủ để tự động vượt qua một xung đột với hạn hoặc lệnh chặn mới.
- Khi còn lượt giao ngoại tuyến chưa đối soát, không tự đưa các kiện liên quan lên bảng kê bàn giao hoàn. Cần trạng thái chờ xác minh và một người chịu trách nhiệm xử lý.
- Khi đồng bộ chứng minh đã giao hợp lệ trước hạn, hủy yêu cầu nhắc hoặc hoàn chưa thực hiện. Nếu có bằng chứng mâu thuẫn, tạm chặn các bước tiếp theo để kiểm tra, không tự tạo hai kết quả giao và hoàn cùng lúc.

Trong luồng giao bình thường, chỉ quét mã nhưng thiếu xác thực, bằng chứng bàn giao hoặc tiền COD bắt buộc thì chưa được phép hoàn tất giao. Nếu hàng đã thực tế được bàn giao có bằng chứng nhưng phát hiện thu thiếu, phải ghi đúng việc hàng đã ra khỏi điểm và mở ngoại lệ tiền riêng; không biến kiện đã giao thành kiện còn trong kho. Chênh lệch tiền phải được giữ như một ngoại lệ riêng, không sửa số tiền phải thu để làm cho bảng kê khớp.

## 6. Hết hạn không đồng nghĩa đã hoàn hàng

Một luồng kiểm soát phù hợp cho điểm có nhân viên có thể là:

```mermaid
flowchart TD
    A["Tác vụ kiểm tra hạn được kích hoạt"] --> B{"Đúng phiên bản và đã tới hạn hiện hành?"}
    B -->|Không| C["Kết thúc tác vụ cũ, không đổi trạng thái"]
    B -->|Có| D{"Đã có bằng chứng nhận hợp lệ?"}
    D -->|Có| E["Dừng nhắc và hoàn; giữ kết quả đã nhận"]
    D -->|Chưa| F{"Có chặn xử lý hoặc lượt ngoại tuyến chưa rõ?"}
    F -->|Có| G["Chờ xác minh, chưa đưa lên bảng kê hoàn"]
    F -->|Không| H["Xác nhận quá hạn và duyệt yêu cầu lấy hoàn"]
    H --> I["Kiểm đếm và lập bảng kê ra điểm"]
    I --> J["Bàn giao thực tế cho bên lấy hoàn"]
    J --> K["Ghi hàng rời điểm và bên nhận trách nhiệm"]
```

Đơn vị có thể cho phép nhận muộn khi hàng vẫn còn tại điểm. Nếu có, phải xác định ai duyệt, mốc cuối được phép, cách hủy yêu cầu lấy hoàn và cách tránh giao đồng thời với lúc đóng bao hoàn. Không để nhân viên tự giao vì “kiện vẫn còn ở đây” sau khi trách nhiệm đã được chuyển sang bên khác.

Các nhánh cần phân biệt:

- **Khách từ chối nhận:** lý do từ chối là một sự kiện riêng, có thể tạo luồng hoàn sớm; không chờ hết hạn rồi gán nhãn không đến nhận.
- **Không liên lạc được:** là kết quả liên hệ, không tự chứng minh khách từ chối.
- **Kiện không tìm thấy:** là ngoại lệ tồn kho; không ghi quá hạn để đóng hồ sơ.
- **Kiện đã bàn giao hoàn:** thông báo và hướng dẫn nhận tại điểm cũ phải dừng; hỗ trợ viên cần thấy hành trình tiếp theo.
- **COD không khớp:** phải xử lý nghĩa vụ tiền độc lập với việc kiện còn ở điểm hay đã giao; không chuyển hoàn một kiện thực tế khách đã nhận chỉ vì đối soát chậm.

Trách nhiệm bảo quản tại điểm không kết thúc chỉ vì hạn khách nhận đã hết. Nó chuyển theo bằng chứng bàn giao thực tế và quy định dịch vụ, không chuyển bằng một tác vụ tự động đổi nhãn.

## 7. Sản phẩm mẫu: nhận một phần và gia hạn phần còn lại

### 7.1. Dữ kiện

Vận đơn giả định **VD-518** gồm hai kiện K1 và K2, cùng người nhận và cùng điểm An Bình. Điểm mở hằng ngày 08:00–18:00, giờ Việt Nam; không có ngày nghỉ trong khoảng xét. Điểm áp dụng chính sách ba ngày lịch và quy tắc gia hạn nêu ở mục 3.2.

Dịch vụ cho phép nhận từng phần. Bảng kê dịch vụ đã phân bổ COD cố định: K1 là **260.000 đồng**, K2 là **160.000 đồng**, tổng **420.000 đồng**; không có phí khác. Không phải nhân viên điểm tự chia tiền.

| Thời điểm trong tháng 05/2026 | Sự kiện và bằng chứng |
|---|---|
| 12/05, 09:00 | Điểm ký nhận K1 trên bảng kê vào điểm; chưa xếp vị trí |
| 12/05, 09:10 | K1 đã xếp đúng vị trí và đủ điều kiện giao; ghi `READY_FOR_PICKUP` |
| 12/05, 09:11 | Nhà cung cấp tiếp nhận thông báo lần đầu của K1 |
| 12/05, 09:12 | Thiết bị gửi lại cùng sự kiện sẵn sàng của K1 |
| 12/05, 09:45 | Nhận phản hồi SMS K1 đã phát thành công |
| 12/05, 12:30 | Điểm ký nhận K2 theo bảng kê bổ sung |
| 12/05, 12:40 | K2 đủ điều kiện giao; tạo thông báo riêng cho K2 |
| 14/05, 17:00 | Khách xác thực, nhận K1; có bằng chứng bàn giao và thu đúng 260.000 đồng |
| 15/05, 17:00 | Người có thẩm quyền duyệt gia hạn K2 đến 18:00 ngày 17/05; ghi phiên bản hạn mới |
| 15/05, 18:00 | Tác vụ kiểm tra hạn cũ của K2 được kích hoạt |
| 17/05, 17:55 | Khách xác thực, nhận K2 trực tuyến; có bằng chứng bàn giao và thu đúng 160.000 đồng |
| 17/05, 18:00 | Tác vụ kiểm tra hạn mới của K2 được kích hoạt |

### 7.2. Người học tự xác định

1. Có được gửi thông báo sẵn sàng K1 lúc 09:00 ngày 12/05 không? Vì sao?
2. Hạn gốc của K1 và K2 là khi nào? Gửi lại sự kiện lúc 09:12 ảnh hưởng gì?
3. Sau lần nhận ngày 14/05, trạng thái vận đơn, tồn tại điểm và nghĩa vụ tiền còn lại là gì?
4. Tác vụ lúc 18:00 ngày 15/05 có được chuyển K2 sang chờ hoàn không?
5. Tác vụ lúc 18:00 ngày 17/05 phải làm gì? Bảng kê COD có những khoản nào?
6. Nếu lần thu tiền K2 chỉ ghi nhận 150.000 đồng nhưng vẫn có bằng chứng đã giao, cần thể hiện ngoại lệ nào?

### 7.3. Gợi ý tự đối chiếu

<details>
<summary>Đáp án 1–6 cho tình huống VD-518</summary>

1. **Chưa được.** Lúc 09:00 chỉ có bằng chứng tiếp nhận vật lý, chưa đủ điều kiện lấy hàng. Đồng hồ chiếm chỗ đã chạy, nhưng `t_ready` của K1 là 09:10.
2. **Cả hai có hạn gốc 18:00 ngày 15/05/2026.** Hai `t_ready` cùng ngày nên ra cùng ngày chốt theo chính sách mẫu, dù giờ đến khác nhau. Sự kiện gửi lại không đổi hạn và không tạo thêm thông báo lần đầu. Phản hồi phát SMS lúc 09:45 cũng không đổi mốc theo chính sách đang áp dụng.
3. **Vận đơn nhận một phần.** K1 đã giao; K2 còn ở điểm và còn quyền nhận. COD K1 phải thu và đã thu là 260.000 đồng; COD K2 còn phải thu là 160.000 đồng. Không ghi vận đơn đã giao đủ và không gửi nhắc K1.
4. **Không.** Hạn hiện hành của K2 là 18:00 ngày 17/05. Tác vụ theo hạn cũ phải kết thúc mà không tạo yêu cầu hoàn hoặc tin quá hạn.
5. **Không chuyển quá hạn và không chuyển hoàn.** K2 đã bàn giao hợp lệ lúc 17:55, trước hạn. Tổng COD thực thu của hai lần là 260.000 + 160.000 = **420.000 đồng**. Bảng kê giữ riêng hai khoản thu gắn với hai lần nhận; số phải thu còn lại của VD-518 bằng 0. Hoàn tất thu tại điểm chưa đồng nghĩa điểm đã nộp đủ tiền cho đơn vị vận chuyển, việc nộp và đối soát có bằng chứng riêng.
6. **Ngoại lệ thu thiếu 10.000 đồng.** Nếu tiền K1 vẫn đúng, tổng thực thu là 410.000 đồng so với nghĩa vụ 420.000 đồng. Giữ trạng thái vật lý đã giao K2, mở xử lý chênh lệch và truy vết ca thu tiền; không tự đổi COD K2 xuống 150.000 đồng, cũng không gán K2 là chưa giao để che thiếu quỹ.

</details>

### 7.4. Đầu ra hoàn chỉnh và lý do thiết kế

Bộ kết quả dưới đây là mẫu đầu ra nghiệp vụ để vận hành và kiểm thử cùng đối chiếu; mã bằng chứng chỉ dùng trong tình huống giả định này. Thời gian đều theo giờ Việt Nam, năm 2026.

| Đối tượng | Kết quả phải lưu và hiển thị |
|---|---|
| Tiếp nhận K1 | Bảng kê vào điểm BK-IN-01 lúc 09:00 ngày 12/05; vị trí AB-01 được xác nhận trước sự kiện sẵn sàng lúc 09:10 |
| Tiếp nhận K2 | Bảng kê bổ sung BK-IN-02 lúc 12:30 ngày 12/05; vị trí AB-02 được xác nhận trước sự kiện sẵn sàng lúc 12:40 |
| Hạn K1 | Hạn gốc = hạn hiện hành = 18:00 ngày 15/05, phiên bản 1; sự kiện lặp lúc 09:12 không tạo hạn mới |
| Hạn K2 | Hạn gốc 18:00 ngày 15/05, phiên bản 1; quyết định GH-02 lúc 17:00 ngày 15/05 tạo hạn hiện hành 18:00 ngày 17/05, phiên bản 2; giữ lịch sử bản 1 |
| Thông báo | TB-K1-SAN-SANG-v1 và TB-K2-SAN-SANG-v1 là hai mục đích lần đầu theo kiện; TB-K2-GIA-HAN-v2 là yêu cầu báo hạn mới của phần còn lại, chưa suy ra đã phát thành công; mỗi thông điệp giữ các lần gửi riêng |
| Lần nhận LN-01 | Ngày 14/05 lúc 17:00: chỉ K1, bằng chứng giao POD-01, phải thu = thực thu 260.000 đồng; vận đơn nhận một phần, tồn 1 kiện |
| Lần nhận LN-02 | Ngày 17/05 lúc 17:55: chỉ K2, bằng chứng giao POD-02, phải thu = thực thu 160.000 đồng; hoàn tất nhận đủ, tồn 0 kiện |
| Bảng kê COD BK-COD-01 | Hai dòng LN-01/K1: 260.000 và LN-02/K2: 160.000 đồng; tổng phải thu = thực thu 420.000, chênh lệch 0; trạng thái nộp tiền chờ bằng chứng nộp riêng |
| Tác vụ hết hạn | Bản 1 của K2 lúc 18:00 ngày 15/05: bỏ qua vì đã có bản 2; bản 2 lúc 18:00 ngày 17/05: kết thúc vì POD-02 hợp lệ; không phát sinh bảng kê hoàn |

Ba lựa chọn thiết kế quan trọng:

1. **Gắn hạn và bằng chứng nhận với kiện:** K1 nhận trước không xóa quyền nhận K2; trạng thái vận đơn chỉ tổng hợp từ hai kết quả vật lý, tránh đóng nhầm toàn bộ đơn hàng.
2. **Lưu phiên bản thay vì sửa đè hạn:** tác vụ cũ được kiểm chứng và bỏ qua có lý do; hỗ trợ viên giải thích được vì sao khách có tin hạn 15/05 nhưng quyền nhận K2 kéo dài tới 17/05.
3. **Tách phải thu, thực thu và đã nộp:** hai lần nhận vẫn truy về đúng dòng bảng kê, không kết luận đã đối soát xong chỉ vì khách đã nhận đủ. Khóa nhận diện thông báo theo mục đích và phiên bản cũng ngăn quét trùng tạo lời mời mới.

**Nhánh ngoại lệ độc lập:** thay riêng thực thu LN-02 bằng 150.000 đồng, giữ nguyên các dữ kiện khác. BK-COD-01 phải có tổng thực thu 410.000 đồng, thiếu 10.000 đồng; mở hồ sơ CL-COD-02 gắn ca thu và POD-02 cho phụ trách đối soát. Hai kiện vẫn đã giao, tồn bằng 0, nhắc nhận bị dừng; hồ sơ không được đóng là đủ tiền cho đến khi có xử lý chênh lệch được ghi nhận. Đây là nhánh thay thế, không cộng thêm một lần giao hoặc khoản thu vào luồng chính.

## 8. Bộ quy tắc và tiêu chí nghiệm thu cho BA

### 8.1. Các quy tắc có thể đưa vào đặc tả

| Mã | Quy tắc nghiệp vụ | Bằng chứng kiểm tra |
|---|---|---|
| Q01 | Chỉ thông báo sẵn sàng sau cổng điều kiện giao, đúng phạm vi kiện hoặc nhóm | Nhật ký tiếp nhận, vị trí, kiểm tra điều kiện và sự kiện sẵn sàng |
| Q02 | Một lần sẵn sàng hợp lệ không bị tạo lại bởi quét trùng | Mã sự kiện, lịch sử xử lý trùng, một mốc `t_ready` |
| Q03 | Hạn có công thức, múi giờ, lịch điểm và phiên bản chính sách xác định | Dữ liệu đầu vào và kết quả tính hạn tái hiện được |
| Q04 | Thông báo sử dụng hạn hiện hành và dữ liệu nhận còn hiệu lực tại thời điểm gửi | Phiên bản nội dung, phiên bản hạn, kết quả kiểm tra trước gửi |
| Q05 | Nhận từng phần không đóng các kiện chưa giao và không tự chia COD | Bằng chứng từng lần nhận, phân bổ COD được duyệt |
| Q06 | Gia hạn hợp lệ thay thế hạn hiện hành, không xóa hạn gốc | Quyết định duyệt và lịch sử phiên bản |
| Q07 | Hết hạn phải đối chiếu với nhận hàng, ngoại lệ và hạn hiện hành | Kết quả rà soát trước yêu cầu hoàn |
| Q08 | Hàng chỉ rời trách nhiệm giữ tại điểm theo bàn giao thực tế hợp lệ | Bảng kê ra điểm, kiểm đếm và xác nhận bên nhận |

Đặc tả còn cần chỉ rõ người chịu trách nhiệm giải quyết thông báo lỗi, điểm đóng cửa và chênh lệch tiền. Nếu ngoại lệ chỉ có trạng thái mà không có người tiếp nhận và thời hạn xử lý, hàng có thể bị giữ vô thời hạn trong hàng chờ.

### 8.2. Các ca nghiệm thu quan trọng

**Ca A: Quét đến điểm nhưng chưa tìm lấy được hàng**

- Cho trước: K1 đã xuất hiện trên bảng kê tiếp nhận, chưa có vị trí lưu và chưa qua cổng điều kiện giao.
- Khi: thiết bị đồng bộ lượt quét đến điểm.
- Thì: tồn vật lý được ghi nhận theo quy trình tiếp nhận; chưa tạo thông báo sẵn sàng và chưa công bố quyền đến lấy.

**Ca B: Quét trùng sau khi đã thông báo**

- Cho trước: K1 đã sẵn sàng với một hạn gốc và một yêu cầu thông báo lần đầu.
- Khi: cùng sự kiện được gửi lại ba lần.
- Thì: không tăng số kiện, không đổi hạn, không tạo ba thông báo mới; vẫn truy vết được việc nhận bản tin lặp.

**Ca C: Vận đơn thiếu một kiện**

- Cho trước: vận đơn hai kiện, chỉ một kiện sẵn sàng.
- Khi: đánh giá điều kiện thông báo.
- Thì: nếu bắt buộc đủ bộ, chưa mời nhận cả vận đơn; nếu cho nhận từng phần và có phân bổ COD hợp lệ, chỉ thông báo phần được giao và tình trạng phần còn lại.

**Ca D: Phản hồi gửi không chứng minh khách đọc**

- Cho trước: nhà cung cấp tiếp nhận SMS nhưng chưa báo kết quả phát.
- Khi: hỗ trợ viên xem lịch sử thông báo.
- Thì: màn hình phân biệt “đã tiếp nhận gửi” với “phát thành công”; không hiển thị “khách đã đọc”. Lỗi quá thời gian chờ đi vào nhánh xử lý đã quy định.

**Ca E: Ngày hạn rơi vào lịch đóng cửa**

- Cho trước: ngày chốt gốc của kiện là một ngày đã được cấu hình đóng cửa.
- Khi: tính hạn theo chính sách mẫu.
- Thì: chọn 18:00 ngày phục vụ kế tiếp, lưu lịch được áp dụng và hiển thị đúng hạn đó trên các kênh.

**Ca F: Gia hạn cạnh tranh với tác vụ hết hạn**

- Cho trước: yêu cầu gia hạn được duyệt trước hạn hiện hành, sinh phiên bản mới.
- Khi: tác vụ hết hạn theo phiên bản cũ chạy sau quyết định này.
- Thì: không chuyển quá hạn, không lập yêu cầu hoàn và không gửi tin theo hạn cũ. Nếu thứ tự ngược lại, xử lý theo quyền phê duyệt ngoại lệ sau hạn, không giả vờ quyết định đã có từ trước.

**Ca G: Cập nhật sai thứ tự sau giao hàng**

- Cho trước: bằng chứng giao K1 hợp lệ đã được chấp nhận.
- Khi: bản tin sẵn sàng cũ đến muộn hoặc phản hồi gửi cũ được đồng bộ.
- Thì: không mở lại K1 và không gửi nhắc đến lấy; lịch sử thông báo vẫn được cập nhật đúng thông điệp nguồn.

**Ca H: Giao sát hạn khi điểm mất kết nối**

- Cho trước: điểm được phép giao ngoại tuyến theo quy tắc cụ thể; có lượt nhận chưa đồng bộ gần thời điểm hết hạn.
- Khi: hệ thống trung tâm tới mốc kiểm tra hết hạn.
- Thì: không mặc định “không thấy bằng chứng trực tuyến” là chưa giao; giữ các kiện liên quan chờ xác minh, không đưa vào bàn giao hoàn. Khi đồng bộ, kiểm tra quyền giao, bằng chứng và tiền theo chính sách trước khi chấp nhận kết quả.

**Ca I: Đúng thời điểm ranh giới**

- Cho trước: hạn hiện hành là 18:00:00 theo giờ điểm, mọi hệ thống đã đối chiếu cùng mốc thời gian.
- Khi: bàn giao được hoàn tất đúng 18:00:00.
- Thì: không tự coi là trong hạn theo quy tắc nhỏ hơn hạn của ví dụ; áp dụng nhánh sau hạn. Việc khách bắt đầu xếp hàng trước 18:00 không tự tạo ngoại lệ nếu chính sách chưa quy định.

**Ca J: Giao một phần và thu thiếu**

- Cho trước: COD K1 phải thu 260.000 đồng, K2 phải thu 160.000 đồng; K1 đã giao và thu đúng.
- Khi: K2 được bàn giao nhưng ghi nhận thực thu 150.000 đồng.
- Thì: lưu bằng chứng giao theo thực tế, ghi thiếu 10.000 đồng, không ghi vận đơn đã thanh toán đủ và không đổi nghĩa vụ gốc. Nhắc nhận không được tiếp tục gửi cho K2 đã giao.

**Ca K: Hết hạn nhưng chưa bàn giao hoàn**

- Cho trước: kiện quá hạn, đang chờ bên lấy hoàn và vẫn nằm tại điểm.
- Khi: người nhận đến xin nhận muộn.
- Thì: chỉ giao nếu chính sách và phê duyệt cho phép, yêu cầu hoàn được hủy hoặc điều chỉnh có kiểm soát; nếu không đủ thẩm quyền thì giữ hàng và chuyển xử lý, không đánh dấu đã hoàn khi chưa có bàn giao.

## 9. Theo dõi chất lượng vận hành và đầu ra phân tích

Các chỉ số nên gắn với đúng mẫu số và đúng loại thời gian:

- **Độ trễ sẵn sàng → tạo thông báo:** đo từ cổng điều kiện giao đến lúc yêu cầu gửi được tạo; không trộn với độ trễ phát của nhà cung cấp.
- **Tỷ lệ phát thông báo trong mục tiêu:** số thông điệp được phát hợp lệ trong khoảng cam kết chia cho số thông điệp đến hạn đánh giá. Tách riêng thất bại, chưa rõ kết quả và chưa đủ thời gian quan sát.
- **Tỷ lệ thông báo sai sẵn sàng:** các trường hợp khách được mời nhưng không thể nhận do lỗi điều kiện tại điểm; phân loại nguyên nhân như không tìm thấy, thiếu kiện, sai COD hoặc điểm đóng cửa.
- **Tồn lưu theo tuổi kiện:** tính từ nhận trách nhiệm tại điểm, phân biệt chờ xử lý, còn hạn nhận, quá hạn và chờ lấy hoàn.
- **Tỷ lệ nhận trước hạn và gia hạn:** tính theo kiện hoặc nhóm theo đúng đơn vị chính sách; không lấy một vận đơn hai kiện làm một kiện đã nhận đủ.
- **Chất lượng xử lý ngoại lệ:** thời gian giải quyết gửi lỗi, số kiện bị đưa vào hoàn theo hạn cũ, số lượt bàn giao bị mâu thuẫn sau đồng bộ.
- **Đối soát COD:** tiền phải thu, thực thu, đã nộp và chênh lệch theo lần nhận, ca thu và bảng kê liên quan; không suy từ số lượng thông báo hoặc số lần quét.

Đầu ra của BA cho chủ đề này cần làm rõ được: điều kiện sẵn sàng, đơn vị tính hạn, công thức và lịch áp dụng, nội dung thông báo, trạng thái riêng của hàng và thông báo, quyền gia hạn, nhánh hết hạn, bằng chứng nhận hoặc hoàn và các tiêu chí nghiệm thu khi dữ liệu đến không đúng trình tự.

Điểm kiểm tra cuối cùng là khả năng giải thích một kiện cụ thể: **Vì sao được mời đến nhận? Được nhận phần nào và phải trả bao nhiêu? Hạn hiện tại do quy tắc hay quyết định nào tạo ra? Nếu chưa nhận hoặc đã giao mà tiền chưa khớp, ai đang chịu trách nhiệm và bước tiếp theo là gì?** Nếu chưa trả lời được bằng dữ liệu và bằng chứng, quy trình thông báo và lưu tại điểm vẫn còn khoảng trống.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân hoặc hệ quả tại điểm | Cách sửa cụ thể |
|---|---|---|
| 1. Quét đến điểm là gửi ngay lời mời nhận | Nhầm tiếp nhận vật lý với đủ điều kiện; khách tới khi kiện còn trong túi hoặc chưa rõ COD | Sai: thông báo ngay từ quét vào. Đúng: kiểm tra bảng kê, vị trí, phạm vi giao và nghĩa vụ tiền rồi mới tạo sự kiện sẵn sàng |
| 2. Cộng 72 giờ cho chính sách ba ngày lịch chốt 18:00 | Hai công thức cho kết quả khác nhau, nhân viên và khách nhìn thấy hai hạn | Lưu đơn vị đếm, giờ chốt, múi giờ và lịch điểm; kiểm thử cả kiện sẵn sàng đầu ngày, cuối ngày và ngày hạn đóng cửa |
| 3. Thử gửi SMS lại là đặt lại hạn | Hàng chiếm chỗ dài hơn không được duyệt, có thể gia hạn vô hạn do lỗi mạng | Giữ `t_ready` và hạn; lưu lần thử gửi riêng, mở ngoại lệ gửi lỗi và chỉ tạo bản hạn mới khi có quyết định hợp lệ |
| 4. Gia hạn trên màn hình nhưng tác vụ cũ vẫn chuyển hoàn | Tác vụ giữ bản hạn cũ, bỏ qua lịch sử phê duyệt | Trước khi đổi trạng thái hoặc lập bảng kê hoàn, đọc lại hạn và phiên bản hiện hành; tác vụ cũ kết thúc không tác động |
| 5. Khách nhận K1 là đóng vận đơn hai kiện và thu toàn bộ COD | Mất theo dõi K2, dễ thu lặp hoặc gửi nhắc sai | Gắn lần nhận, POD và COD với phạm vi kiện; K1 đã giao, K2 còn ở điểm thì vận đơn vẫn nhận một phần |
| 6. Sắp trạng thái theo thời điểm bản tin đến trung tâm | Sự kiện sẵn sàng cũ đến sau POD có thể mở lại hàng đã giao, phát sinh nhắc hoặc hoàn nhầm | Lưu cả hai mốc thời gian và nguồn bằng chứng; bản tin cũ chỉ bổ sung lịch sử, không đảo kết quả giao đã hợp lệ |
| 7. Hết hạn là đã hoàn; thu thiếu thì đổi COD cho khớp | Trộn trách nhiệm giữ hàng với quyền nhận và trách nhiệm tiền; tồn kho hoặc quỹ bị che lệch | Chỉ ghi rời điểm khi có bảng kê bàn giao thực tế; giữ nguyên COD phải thu, ghi thực thu và hồ sơ chênh lệch, kể cả khi hàng đã giao |

## Bài thực hành

Bốn bài độc lập, không cộng gộp số tiền hoặc sự kiện giữa các bài. Tất cả thời gian dưới đây là giờ Việt Nam trong năm 2026; hàng thông thường hợp lệ. Trừ quy tắc riêng được nêu, điểm mở 08:00–18:00, hạn là 18:00 của ngày cách ngày sẵn sàng ba ngày lịch, dời sang ngày phục vụ tiếp theo nếu ngày hạn đóng cửa; bàn giao phải hoàn tất trước hạn. Không có phí khác.

### Bài 1. Xác định mốc sẵn sàng và nội dung thông báo

**Đầu vào:** Kiện P11, vận đơn V11 chỉ có một kiện, COD bằng 0. Ngày 20/05, ký nhận vào điểm lúc 08:10, xác nhận vị trí và đủ mọi điều kiện giao lúc 10:20; thiết bị gửi lại cùng mã sự kiện sẵn sàng lúc 10:21. Không có ngày đóng cửa trong khoảng xét. Chưa tạo yêu cầu thông báo trước đó. Điểm nhận Mẫu A, địa chỉ giả định 10 Đường A; xác thực bằng mã trong ứng dụng.

**Yêu cầu đầu ra:** (1) Nêu mốc bắt đầu tuổi tồn, mốc được mời nhận và hạn nhận; (2) xác định số yêu cầu thông báo lần đầu sau hai bản tin; (3) viết một thông báo ngắn có phạm vi hàng, điểm, giờ phục vụ, hạn, tiền và cách xác thực.

### Bài 2. Tính hạn qua ngày đóng cửa và phiên bản gia hạn

**Đầu vào:** Kiện P22 sẵn sàng 16:00 ngày 10/06. Điểm đóng cửa ngày 13 và 14/06, các ngày khác mở bình thường. Ngày 15/06 lúc 17:00, người có thẩm quyền duyệt lần gia hạn duy nhất thêm hai ngày lịch so với hạn đang áp dụng, tới 18:00 ngày 17/06; có lý do và đủ công suất. Kiện chưa nhận, không có ngoại lệ khác. Tác vụ theo bản hạn ban đầu chạy lúc 18:00 ngày 15/06.

**Yêu cầu đầu ra:** (1) Tính hạn gốc sau áp dụng lịch, hạn hiện hành và số phiên bản; (2) quyết định tác vụ cũ được làm gì; (3) liệt kê ba thông tin bắt buộc trong thông báo gia hạn để khách không dùng hạn cũ.

### Bài 3. Giao ngoại tuyến, bản tin đến muộn và tiền thiếu

**Đầu vào:** Kiện P33 có hạn phiên bản 1 là 18:00 ngày 08/07, COD phải thu 180.000 đồng. Điểm được phép giao ngoại tuyến bằng dữ liệu quyền nhận không quá hai giờ, đã tải lúc 16:30. Từ 17:00 tới 18:20 điểm mất kết nối; trung tâm biết ca mất kết nối này có thể còn lượt giao chưa đồng bộ. Lúc 17:56, khách được xác thực và có POD, thực thu ghi 170.000 đồng. Nhật ký đồng bộ lúc 18:20; rà soát xác nhận dữ liệu quyền nhận, thời điểm, POD và việc không có lệnh chặn mới đều hợp lệ. Lúc 18:25, sự kiện sẵn sàng cũ từ buổi sáng mới đến trung tâm. Chưa có bàn giao hoàn thực tế.

**Yêu cầu đầu ra:** (1) Nêu quyết định của trung tâm tại 18:00 và sau rà soát lúc 18:20; (2) xác định trạng thái vật lý, khoản chênh lệch và việc nhắc nhận; (3) chỉ ra tác động của bản tin 18:25 và hai loại thời điểm phải lưu. Không coi thu thiếu là một cách giao được phép trong luồng bình thường.

### Bài 4. Thiết kế quy tắc cho vận đơn nhiều kiện

**Đầu vào:** Vận đơn V44 gồm A, B, C; cho nhận từng phần với COD được duyệt lần lượt 100.000, 200.000 và 0 đồng. Cả ba đã được điểm nhận trách nhiệm. A sẵn sàng và có hạn hiện hành 18:00 ngày 12/08; B lúc 09:00 ngày 12/08 còn chặn do chưa xác định được vị trí, dù đã có quét đến điểm; B chưa từng qua cổng sẵn sàng nên chưa xác lập hạn nhận; C sẵn sàng, có hạn 18:00 ngày 13/08. Lúc 10:00 ngày 12/08, khách xác thực nhận A và thu đúng 100.000 đồng, có POD; C chưa nhận. Lúc 11:00 nhận lại sự kiện sẵn sàng cũ của A; lúc 17:00 B vẫn bị chặn. Không được tự gia hạn hoặc ghi quá hạn để xóa ngoại lệ tồn kho.

**Yêu cầu đầu ra:** (1) Lập bảng ba dòng A/B/C về hàng ở điểm, quyền mời nhận, COD đã thu/còn phải thu; (2) viết bảng quyết định tối thiểu ba dòng cho nhắc A, thông báo B và nhắc C tại 11:00; (3) viết hai ca Cho trước–Khi–Thì cho bản tin cũ của A và chặn của B; (4) nêu người phụ trách và hành động tiếp theo với B lúc 17:00. Không tự đóng V44 vì đã nhận một phần.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

1. **Bài 1:** Tuổi tồn từ 08:10, quyền mời nhận từ 10:20 ngày 20/05; hạn 18:00 ngày 23/05. Chỉ một yêu cầu lần đầu vì 10:21 là cùng sự kiện, không phải lần sẵn sàng mới. Mẫu: “Kiện P11 thuộc V11 đã sẵn sàng tại điểm Mẫu A, 10 Đường A. Mở 08:00–18:00; hoàn tất nhận trước 18:00 ngày 23/05/2026, giờ Việt Nam. Không thu COD, không có phí khác. Xuất trình mã trong ứng dụng để xác thực.” Không lấy 08:10 làm mốc thông báo vì chưa có vị trí và điều kiện giao.
2. **Bài 2:** Ngày chốt theo phép cộng là 13/06 nhưng điểm đóng 13–14/06, nên hạn gốc bản 1 là 18:00 ngày 15/06. Quyết định lúc 17:00 còn trước hạn, tạo bản 2 với hạn hiện hành 18:00 ngày 17/06, giữ nguyên hạn gốc. Tác vụ bản 1 phải kết thúc, không chuyển quá hạn hoặc lập hoàn vì bản hạn đã lỗi thời. Thông báo gia hạn cần có mã kiện P22, hạn mới đầy đủ ngày/giờ/múi giờ thay thế hạn trước và thông tin điểm/giờ nhận hiện hành; thêm tham chiếu hỗ trợ khi cần.
3. **Bài 3:** Tại 18:00, giữ chờ xác minh vì có ca mất kết nối và lượt nhận có thể chưa về trung tâm; chưa đưa P33 lên bảng kê hoàn. Sau rà soát, công nhận hàng đã giao lúc 17:56: dữ liệu sử dụng mới 86 phút, dưới hai giờ, và bằng chứng khác hợp lệ. Dừng nhắc nhận và hủy yêu cầu hoàn chưa thực hiện nếu có; ghi phải thu 180.000, thực thu 170.000, thiếu 10.000 đồng, chuyển phụ trách ca và đối soát xử lý. Không cấp phép thu thiếu, không sửa nghĩa vụ gốc. Bản tin 18:25 chỉ vào lịch sử, không mở lại kiện. Lưu thời điểm nghiệp vụ 17:56 và thời điểm nhận đồng bộ 18:20 để không nhầm giao sau hạn.
4. **Bài 4:** Bảng kết quả: A đã ra điểm theo POD, không mời nhận nữa, đã thu 100.000/còn 0; B vẫn thuộc trách nhiệm điểm nhưng vị trí chưa rõ, không mời nhận, đã thu 0/còn 200.000; C vẫn ở điểm, còn quyền nhận trước hạn, đã thu 0/còn 0. Tổng thực thu 100.000 và nghĩa vụ chưa thu 200.000; COD bằng 0 của C không có nghĩa C đã giao. Bảng quyết định tối thiểu: A đã giao → bỏ nhắc; B đang chặn → không thông báo sẵn sàng; C chưa nhận, còn hạn → chỉ gửi nhắc nếu đến lịch và chưa có yêu cầu cùng mục đích. Ca 1: Cho trước POD A đã hợp lệ; Khi bản tin sẵn sàng cũ tới 11:00; Thì giữ A đã giao, không phát lời mời. Ca 2: Cho trước B chỉ có quét vào và chưa rõ vị trí; Khi đánh giá thông báo; Thì chặn gửi, mở việc tra tìm theo bảng kê. Lúc 17:00, trưởng điểm chịu trách nhiệm kiểm đếm và tìm B, phối hợp bên bàn giao nếu lệch; hỗ trợ theo dõi ảnh hưởng tới khách và xin quyết định có thẩm quyền khi cần, không tự gán hạn hoặc nhãn quá hạn cho B. V44 vẫn nhận một phần với hai kiện chưa bàn giao khách, trong đó B là ngoại lệ tồn kho.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhà cung cấp đã tiếp nhận SMS chưa đủ để kết luận khách đã biết hạn nhận?
2. Một kiện chuyển sang giá lưu khác trong cùng điểm có được tạo lại `t_ready` không? Vì sao?
3. Khác biệt về trách nhiệm giữa “quá hạn nhận” và “đã bàn giao hoàn” là gì?
4. Khi quy định chỉ cho giao đủ bộ, một kiện trong vận đơn đã sẵn sàng có đủ để mời nhận cả vận đơn không?
5. Vì sao số tiền COD còn lại bằng 0 không chứng minh tất cả kiện đã giao hoặc điểm đã nộp tiền?
6. Thông báo chứa hạn cũ vừa phát thành công sau quyết định gia hạn có khôi phục hạn cũ không? Hỗ trợ viên cần tra gì?

<details>
<summary>Đáp án tự kiểm tra 1–6</summary>

1. Tiếp nhận chỉ chứng minh bên gửi tin đã nhận yêu cầu; chưa chứng minh phát tới thiết bị, càng không chứng minh đã đọc. Cần lưu từng mức kết quả và áp dụng nhánh gửi lỗi/chưa rõ kết quả của dịch vụ.
2. Không. Chuyển giá chỉ đổi vị trí nội bộ, không phải lần đầu kiện đủ điều kiện giao; tạo lại mốc sẽ âm thầm kéo dài hạn và phát trùng thông báo.
3. Quá hạn chỉ kết thúc quyền nhận thông thường theo chính sách; điểm vẫn bảo quản hàng. Bàn giao hoàn cần kiểm đếm, bảng kê và xác nhận bên nhận trách nhiệm, mới phản ánh hàng thực tế rời điểm.
4. Không. Phải kiểm tra đủ nhóm bắt buộc; kiện đến trước vẫn tính tuổi tồn nhưng chưa tạo quyền nhận cả vận đơn, tránh khách đến mà không được giao đúng bộ.
5. Kiện có COD bằng 0 vẫn có thể chưa nhận, còn tiền đã thu có thể chưa nộp. POD xác nhận vật lý và bằng chứng thu/nộp xác nhận dòng tiền phải được tra riêng.
6. Không. Phản hồi chỉ cập nhật thông điệp cũ. Hỗ trợ viên tra mã thông điệp, nội dung và phiên bản hạn của nó, quyết định gia hạn cùng hạn hiện hành để hướng dẫn khách và xử lý tin cũ gây nhầm.

</details>

## Checklist nghiệm thu

- [ ] Xác định rõ hạn áp dụng theo kiện, nhóm hay vận đơn; thử nhận một phần không đóng nhầm phần còn lại.
- [ ] Chặn lời mời nhận nếu chỉ có quét đến điểm mà chưa có vị trí, điều kiện giao hoặc phân bổ COD hợp lệ.
- [ ] Tái tính được hạn từ `t_ready`, công thức, múi giờ, lịch điểm và phiên bản chính sách đã lưu.
- [ ] Kiểm thử ngày đóng cửa và bàn giao đúng mốc hạn để hai phía áp dụng cùng quy tắc ranh giới.
- [ ] Gửi lại cùng sự kiện không đổi hạn, không tăng tồn và không tạo thêm yêu cầu thông báo lần đầu.
- [ ] Thông báo hiển thị đúng phạm vi kiện, tiền cần trả, địa chỉ, giờ phục vụ và ngày giờ hạn hiện hành; không lộ đầy đủ mã nhận cho người không cần xem.
- [ ] Phân biệt tiếp nhận gửi, phát thành công, thất bại và chưa rõ kết quả; có đầu mối xử lý gửi lỗi.
- [ ] Gia hạn giữ được hạn gốc, người duyệt, lý do và phiên bản mới; tác vụ hạn cũ không còn quyền chuyển hoàn.
- [ ] POD đã chấp nhận không bị đảo ngược bởi sự kiện sẵn sàng đến muộn; nhắc nhận dừng cho đúng kiện đã giao.
- [ ] Lượt giao ngoại tuyến chưa xác minh được chặn khỏi bảng kê hoàn; khi đồng bộ lưu cả giờ nghiệp vụ và giờ tiếp nhận.
- [ ] Bảng kê COD đối chiếu được từng lần nhận: phải thu, thực thu, đã nộp và chênh lệch; thu thiếu không sửa giảm nghĩa vụ gốc.
- [ ] Chỉ kết thúc trách nhiệm giữ hàng tại điểm theo bằng chứng bàn giao thực tế; yêu cầu lấy hoàn chưa được coi là đã hoàn.

## Tài liệu tham khảo

Các nguồn dùng để đối chiếu cách mô tả dịch vụ nhận tại điểm và bằng chứng sự kiện; không nguồn nào ở đây được dùng để mặc định quy tắc ba ngày hoặc hai ngày gia hạn của tình huống giả định.

1. [DHL Express – On Demand Delivery](https://delivery.dhl.com/). Tra cứu lựa chọn nhận tại Service Point và các tùy chọn quản lý giao nhận theo thị trường, đối chiếu thông tin khách cần biết khi đổi cách nhận.
2. [UPS – cổng thông tin chính thức](https://www.ups.com/). Chọn thị trường rồi tra “UPS Access Point” và hướng dẫn nhận kiện để đối chiếu thông báo, điều kiện lấy hàng và thời gian giữ của dịch vụ tương ứng; không áp một thời hạn cho mọi thị trường.
3. [GS1 – EPCIS Standard](https://ref.gs1.org/standards/epcis/). Tra cấu trúc sự kiện truy vết, thời điểm sự kiện và ghi nhận, địa điểm đọc/địa điểm nghiệp vụ để đặc tả bằng chứng tiếp nhận, sẵn sàng và bàn giao; đây không phải nguồn quy định hạn lưu thương mại.
