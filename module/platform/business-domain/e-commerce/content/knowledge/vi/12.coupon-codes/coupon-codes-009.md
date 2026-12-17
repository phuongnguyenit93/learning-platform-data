# Xác định chính sách hoàn lượt khi đơn bị hủy, trả một phần hoặc hoàn toàn

> **Trọng tâm bài học:** Đặc tả lúc nào một quyền đang giữ được giải phóng và lúc nào một lượt đã dùng được khôi phục khi đơn bị hủy hoặc trả hàng. **Nguyên tắc cốt lõi:** Quyết định phải bám vào lần dùng gốc, phần lượng được chấp thuận và bằng chứng tiền theo chính sách; hoàn tiền không tự sinh thêm lượt, còn hoàn lượt không bảo đảm mã còn hạn hay giỏ mua lại có hàng.

## Mục tiêu học tập

- Phân biệt giải phóng giữ, khôi phục lượt đã dùng và cấp quyền bù bằng trạng thái cùng căn cứ của từng tác động.
- Thiết kế bảng quyết định xác định chủ thể, phạm vi lượng, mốc có thẩm quyền, điều kiện tiền và hạn dùng được bảo lưu.
- Tính tiền hoàn theo thực trả từng phần lượng và đối chiếu tiền hoàn lũy kế với tiền còn giữ, không biến mệnh giá mã thành tiền mặt.
- Kiểm chứng khôi phục tối đa một lần khi trả nhiều đợt, nhận sự kiện gửi lại hoặc nhiều tiến trình cùng đánh giá quyền gốc.
- Viết tiêu chí nghiệm thu và hồ sơ bàn giao cho các nhánh chờ tiền, hết hạn mã, trả bị từ chối và mua lại tranh quyền hoặc chiếc hàng cuối.

## 1. Hoàn lượt là trả lại một quyền, không phải hoàn một khoản tiền

Khách đã dùng mã giảm 100.000đ cho một đơn gồm hai áo và một túi. Sau đó một áo bị hủy, một món được trả lại hoặc toàn bộ đơn không thể giao. Câu hỏi “có hoàn mã không?” chưa đủ để triển khai. Cửa hàng cần quyết định **lượt nào**, thuộc **lần sử dụng nào**, được trả lại cho **ai**, theo **sự kiện nào** và còn dùng được đến **khi nào**. Song song với quyết định đó là số tiền thực tế phải hoàn cho từng phần hàng. Hai quyết định liên quan nhưng không thể thay thế nhau.

Nếu coi mỗi khoản hoàn tiền là một lần hoàn lượt, một đơn trả ba lần có thể tạo ba quyền sử dụng mới. Nếu chỉ nhìn trạng thái toàn đơn, hệ thống có thể không hoàn quyền dù toàn bộ hàng thuộc mã đã được thu hồi, chỉ vì một mặt hàng không áp mã vẫn được giữ. Ngược lại, việc hệ thống đã gửi yêu cầu hủy hoặc yêu cầu hoàn tiền chưa chứng minh giao dịch đã kết thúc đúng điều kiện để cấp lại quyền.

Bài học tập trung vào hợp đồng nghiệp vụ cho vòng đời mã ưu đãi, từ quyền đang giữ đến lượt đã sử dụng và quyết định khôi phục. Các chính sách, thời hạn và số liệu bên dưới là **giả định của cửa hàng mẫu**, không phải mặc định của một nền tảng hay kết luận pháp lý. Trong dự án thật, chính sách cần được chủ sở hữu chương trình chốt rõ trước khi viết tiêu chí nghiệm thu.

Đầu ra phân tích cần trả lời được năm câu hỏi:

- Sự kiện đang xử lý là giải phóng quyền giữ chưa dùng hay khôi phục một lượt đã dùng?
- “Hủy hết” hoặc “trả hết” được xét trên toàn đơn, nhóm giao, lần đổi mã hay tập hàng nào?
- Tiền hoàn của từng dòng được tính từ giao dịch nào, không chạy lại điều kiện nào?
- Nếu được hoàn lượt, quyền quay về đúng chủ thể, giới hạn và cửa sổ thời gian nào?
- Khi yêu cầu, sự kiện hoặc kết quả tiền bị gửi lại, bằng chứng nào bảo đảm không hoàn thêm quyền hoặc tiền?

## 2. Định danh đúng đơn vị trước khi viết bảng hoàn lượt

### 2.1. Tách chương trình, chuỗi mã, quyền và lần sử dụng

Một chương trình có thể phát hành nhiều chuỗi mã; một chuỗi mã công khai có thể được nhiều khách dùng; một quyền cá nhân có thể được thay chuỗi khi mã bị lộ. Vì vậy, chuỗi ký tự khách nhập không phải định danh đủ mạnh cho quyết định hoàn lượt.

| Đối tượng nghiệp vụ | Ví dụ | Vai trò trong quyết định |
|---|---|---|
| Chương trình | CP-100 | Chứa điều kiện, ngân sách và các giới hạn chung |
| Chuỗi mã | MOC100 | Cách khách yêu cầu áp dụng; có thể là mã công khai hoặc bí danh |
| Quyền được cấp | EN-K1 | Gắn với đúng khách và điều kiện cấp; không tự chuyển cho người trả hộ |
| Giữ quyền | H1 | Chiếm tạm một phần khả dụng cho một lần mua còn hiệu lực |
| Lần sử dụng đã ghi nhận | U1 | Nguồn gốc duy nhất của khả năng khôi phục lượt trong ca sau mua |
| Quyết định khôi phục | RS-U1 | Nối tới U1, nêu chính sách, căn cứ và kết quả thực tế |
| Lần mua sử dụng quyền lại | U2 | Giao dịch mới, phải qua toàn bộ kiểm tra hiện hành |

Thay chuỗi `MOC100` bằng `MOC100-R` không được tạo một quyền khác để vượt giới hạn. Ngược lại, hai khách dùng cùng chuỗi công khai không có nghĩa lượt của người này được trả sang người kia. Nếu cần phát hành quyền bù thay cho quyền gốc, đó là một quyết định có liên kết và hạn mức riêng, không được gọi chung là “mở lại mã” rồi bỏ dấu vết.

### 2.2. Một lần dùng có thể đi qua nhiều đơn hoặc nhiều kiện

Khách chốt một giỏ, sau đó cửa hàng tách thành hai đơn nhà bán hoặc ba kiện giao. Chính sách có thể đếm một lượt theo lần chấp nhận giỏ ban đầu. Khi đó, hủy một đơn con chỉ là một phần của cùng U1, không tự tạo quyền khôi phục toàn lượt.

Cần lưu liên kết từ U1 đến:

- Lần mua gốc và khách sở hữu quyền.
- Những dòng, biến thể, chào bán và phần số lượng đã góp điều kiện hoặc nhận lợi ích.
- Các đơn con, nhóm giao và nhánh xử lý sau mua liên quan.
- Các lượng đã hủy, đã giao, được chấp thuận trả và còn giữ lại.
- Các nghĩa vụ tiền phát sinh trên đúng phần lượng đó.

Đơn bị tách, gộp nhãn hoặc đổi cách hiển thị không thay đổi số lượt ban đầu. Chính sách khôi phục cần dựa trên quan hệ nghiệp vụ đã lưu, không dựa trên việc một màn hình đang có bao nhiêu mã đơn.

## 3. Phân biệt giải phóng giữ, khôi phục lượt và cấp quyền bù

### 3.1. Giải phóng một quyền chưa dùng

Giả sử cửa hàng giữ lượt khi chấp nhận đơn chờ trả tiền, nhưng chỉ ghi lượt đã dùng khi có bằng chứng thu tiền thành công. Nếu khách hủy trước thời điểm ghi dùng, hoặc hết hạn giữ và đơn đã được kết thúc, hệ thống **giải phóng H1**. Không có U1 đã dùng để “hoàn” theo nghĩa sau mua.

Ví dụ một chiến dịch giới hạn 100 lượt, đang giữ 2, đã dùng ròng 97 thì còn 1 chỗ về mặt số lượng. Giải phóng một trong hai giữ làm số đang giữ từ 2 xuống 1, số đã dùng ròng vẫn là 97; số còn chỗ tăng thành 2. Nếu vừa giảm đang giữ, vừa giảm đã dùng, cửa hàng tạo ra thêm một chỗ không tồn tại.

Thanh toán thất bại chỉ là một đầu vào. Hệ thống phải biết thất bại đó có kết thúc lần mua và quyền giữ hay khách còn được đổi phương thức trong hạn. Không giải phóng lượt ngay ở mọi lần thử tiền thất bại nếu đơn vẫn đang giữ quyền hợp lệ.

### 3.2. Khôi phục một lượt đã dùng

Nếu U1 đã được ghi nhận, việc đơn bị hủy sau đó không xóa sự thật U1 từng xảy ra. Một chính sách có thể cho phép khôi phục quyền tương ứng, ghi một kết quả đảo quyền có liên kết tới U1. Lịch sử vẫn giữ được cả sử dụng, nguyên nhân hậu mãi và quyết định khôi phục.

Với đơn vị “một lượt cho một lần mua”, một lần trả 1/2 dòng không tạo ra 0,5 lượt trừ khi chương trình thật sự định nghĩa quyền có thể chia nhỏ. Không suy phần lượt từ tỷ lệ tiền hoàn. Mã giảm 100.000đ không phải một ví tiền 100.000đ được hoàn dần theo số tiền hàng trả.

### 3.3. Quyền bù là một hành động khác

Cửa hàng có thể không cho dùng lại mã gốc đã hết hạn nhưng cấp một quyền bù trong bảy ngày vì lỗi giao hàng. Nếu chọn cách đó, cần chốt:

1. Ai được phép quyết định cấp bù và căn cứ nào được chấp nhận.
2. Quyền bù thay thế toàn bộ hay bổ sung cho quyền gốc.
3. Mệnh giá, điều kiện, người dùng, thời hạn và ngân sách của quyền bù.
4. Liên kết chống cấp lại cho cùng U1 hoặc cùng sự cố.
5. Thông điệp cho khách phân biệt mã gốc với quyền mới.

Không vừa mở lại quyền gốc còn dùng được, vừa cấp quyền bù tương đương nếu chính sách chỉ cho một lần khắc phục. Một khoản hỗ trợ riêng được phê duyệt vẫn có thể tồn tại, nhưng phải được ghi đúng tên và phạm vi thay vì vô tình nhân quyền.

## 4. Viết hợp đồng hoàn lượt có thể thi hành

Một câu như “hủy đơn được hoàn mã” bỏ ngỏ hầu hết các quyết định quan trọng. Bảng hợp đồng nên chứa tối thiểu các mục sau.

| Mục cần chốt | Câu hỏi phải trả lời | Ví dụ giả định |
|---|---|---|
| Đơn vị lượt | Đếm đơn, lần mua, khách hay số lượng? | Một lượt cho một lần chấp nhận giỏ |
| Sự kiện ghi dùng | Đơn được nhận, thu tiền hay giao thành công? | Đơn trả trước ghi dùng khi xác nhận thu thành công |
| Chủ thể nhận lại | Khách mua, người trả hộ hay tài khoản khác? | Đúng khách sở hữu quyền gốc |
| Phạm vi xét hết | Toàn đơn hay tập hàng của lần dùng? | Toàn bộ phần lượng nhận lợi ích của U1 |
| Lý do được hỗ trợ | Hủy do cửa hàng, khách hay chất lượng có khác nhau? | Nêu từng nhóm nguyên nhân, không suy từ chuỗi tự do |
| Mốc có thẩm quyền | Mới yêu cầu hay đã quyết định cuối? | Hủy đã được chấp thuận; trả đã nhận và kiểm tra đạt |
| Điều kiện tiền | Chờ nghĩa vụ hoàn hay chờ kết quả xác nhận? | Ca mẫu chờ các nghĩa vụ liên quan hoàn thành công |
| Cách khôi phục | Giải phóng giữ, đảo lượt dùng hay cấp bù? | Đảo đúng một U1, không phát thêm quyền độc lập |
| Giới hạn chịu tác động | Mã, khách, chiến dịch có cùng thay đổi không? | Đảo đóng góp một lượt tại các phạm vi đã bị U1 chiếm |
| Hạn sử dụng | Giữ hạn cũ, gia hạn hay cửa sổ mới? | Giữ hạn gốc, không tự kéo dài |
| Ngân sách | Có trả lại quỹ tài trợ không? | Quyết định riêng; không cộng tiền hoàn hàng vào quỹ mã |
| Chống lặp | Khóa theo yêu cầu hay theo quyền gốc? | Một kết quả khôi phục tối đa cho U1 |
| Thay đổi chính sách | Bản nào áp cho giao dịch đã nhận? | Bản đã cam kết với U1, trừ điều chỉnh riêng được duyệt |

Cần phân biệt “đủ điều kiện được khôi phục” với “đã khôi phục thành công”. Nếu thao tác quyền đang chờ xử lý hoặc kết quả chưa rõ, giao diện không được hứa khách đã có một lượt dùng mới. Có thể thông báo đã tiếp nhận yêu cầu và nêu bước còn chờ theo đúng thực tế.

Hợp đồng cũng cần quy định khi chỉ có một phần yêu cầu trả được chấp thuận. Một yêu cầu trả toàn bộ ba món nhưng kiểm tra chỉ chấp thuận hai món không thể được đánh giá như ba món đã rời khỏi giao dịch.

## 5. Chọn phạm vi “toàn bộ” theo đúng quyền đã dùng

### 5.1. Toàn đơn, toàn nhóm hay toàn lần đổi mã?

Ba chính sách sau đều có thể được cửa hàng lựa chọn, nhưng cho kết quả khác nhau:

- **Theo toàn đơn:** Chỉ khôi phục khi mọi lượng hàng thuộc đơn gốc đã kết thúc theo các sự kiện được phép. Hàng không áp mã cũng có thể ảnh hưởng điều kiện nếu hợp đồng nói rõ như vậy.
- **Theo phạm vi lần dùng:** Xét hết những phần lượng nhận lợi ích của U1; hàng ngoài phạm vi không chặn khôi phục. Đây là chính sách dùng cho ca chính trong bài.
- **Theo từng đơn vị quyền chia nhỏ:** Chương trình cấp nhiều quyền độc lập hoặc đếm theo lượng, có thể hoàn từng phần tương ứng. Cần định danh từng quyền; không tự chia một lượt nguyên thành các phân số.

Nhóm vận chuyển không tự trở thành phạm vi hoàn lượt chỉ vì khách trả hàng theo kiện. Một chương trình có thể giảm cho hàng ở hai kiện khác nhau. Cũng có thể một kiện chứa cả hàng được giảm và hàng bị loại. Vì vậy, cần quy chiếu từ dòng/lượng hậu mãi về phạm vi gốc của U1 trước khi kết luận đã hết.

### 5.2. Tập góp ngưỡng khác tập nhận lợi ích

Một chương trình có thể cho hàng B góp ngưỡng nhưng chỉ giảm hàng A. Nếu khách trả hết A nhưng giữ B, kết quả khôi phục phụ thuộc chính sách đã chọn xét tập nào. Không dùng tên “hàng áp dụng” cho cả hai tập rồi để nhóm phát triển tự hiểu.

Nếu chỉ xét tập nhận lợi ích, cần lưu tập đó tại thời điểm U1 được nhận. Không dựng lại từ danh mục hoặc chương trình hiện tại. Một SKU hôm nay bị loại khỏi chương trình không làm biến mất lượng gốc mà U1 từng được giảm. Một dòng nhận giảm bằng 0 vì giới hạn phân bổ cũng cần được giải thích rõ có thuộc phạm vi quyền hay không theo hợp đồng, không chỉ lọc các dòng có số tiền giảm dương.

### 5.3. Không tính số lượt từ tiền hoàn

Giả sử U1 giảm 100.000đ và một món có thực trả 270.000đ được hoàn. Không có phép tính đúng mặc định nào như `270.000 / tổng đơn` để suy ra số lượt cần trả. Lượt là đơn vị quyền; khoản hoàn là nghĩa vụ tiền. Cửa hàng có thể hoàn hết tiền của một dòng mà không trả lượt, hoặc khôi phục một lượt sau khi các lượng có lợi ích đều rời giao dịch, dù phí giao gốc không được hoàn theo chính sách mẫu.

## 6. Bảng phân xử hủy, trả một phần và trả hết

Bảng sau là khung phân tích. Cột kết quả dùng chính sách mẫu: một lượt nguyên cho U1; phần chưa dùng được giải phóng; sau dùng chỉ khôi phục khi toàn bộ phạm vi nhận lợi ích đã hủy hoặc được chấp thuận trả, không còn nghĩa vụ tiền liên quan chưa hoàn tất; giữ hạn gốc. Các trường hợp thực tế khác phải được ghi thành chính sách khác, không âm thầm áp dụng lại bảng này.

| Mã | Dữ kiện có thẩm quyền | Kết quả về lượt | Kết quả tiền/hàng cần giữ riêng |
|---|---|---|---|
| R01 | Chỉ xem trước mã, chưa giữ quyền | Không có lượt để trả | Không hoàn tiền khi chưa có khoản thu |
| R02 | H1 còn hiệu lực, chưa ghi dùng; đơn được hủy dứt điểm | Giải phóng H1 đúng một lần | Kết thúc giữ tồn theo chính sách riêng |
| R03 | Một lần thử tiền thất bại nhưng đơn còn hạn đổi phương thức | Chưa tự giải phóng H1 | Không ghi thu hoặc hoàn khi chưa có bằng chứng |
| R04 | H1 đã hết hạn và đơn đã kết thúc; sự kiện hết hạn gửi lại | Không giải phóng thêm | Tiền đến muộn đi nhánh đối soát, không phục hồi đơn |
| R05 | U1 đã dùng, mới gửi yêu cầu hủy | Chưa khôi phục | Không coi gửi yêu cầu là đã hủy hoặc đã hoàn |
| R06 | Một phần lượng thuộc phạm vi U1 đã hủy/trả, phần khác còn giữ | Không hoàn phần lẻ của lượt | Tính hoàn đúng phần lượng được chấp thuận |
| R07 | Toàn bộ phạm vi U1 được hủy/trả nhưng một nghĩa vụ hoàn chưa rõ | Chờ theo chính sách mẫu | Theo dõi cùng nghĩa vụ/tham chiếu, không phát hoàn mới |
| R08 | Toàn bộ phạm vi U1 kết thúc hợp lệ, tiền liên quan hoàn tất | Khôi phục tối đa một lượt của U1 | Không sửa lại phân bổ hoặc thu hồi giảm từ phần giữ |
| R09 | Chỉ hàng ngoài phạm vi U1 bị hủy/trả | Không tác động lượt U1 | Hoàn theo đúng dòng ngoài phạm vi |
| R10 | Đã đủ R08 nhưng cửa sổ mã gốc đã đóng | Ghi kết quả khôi phục theo lịch sử, không hứa quyền dùng mới đang khả dụng | Không tự gia hạn hoặc cấp tiền mặt thay mã |
| R11 | U1 đã khôi phục và quyền được dùng cho U2; nhận lại sự kiện của U1 | Không thay đổi quyền của U2 | Không hoàn tiền thêm cho U1 |
| R12 | Chương trình bị khóa hoặc quỹ tài trợ không đủ khi khách mua lại | U1 vẫn đã xử lý; lần mua mới không tự được nhận | Thông báo lý do mới, không hủy ngầm kết quả hậu mãi cũ |

Lý do hủy hoặc trả cũng có thể là điều kiện. Nếu chương trình chỉ khôi phục khi lỗi thuộc cửa hàng, cần bổ sung đầu vào về nguyên nhân đã được duyệt và ca đối chứng do khách đổi ý. Không tin một lý do do khách tự chọn nếu chính sách đòi kiểm tra vận hành. Ngược lại, không được thay nguyên nhân sau cam kết chỉ để tránh khôi phục quyền mà khách đã được hưởng theo điều khoản.

## 7. Ví dụ hoàn chỉnh: ba lần trả hàng chỉ khôi phục một lượt

### 7.1. Dữ kiện và chính sách giả định

Cửa hàng có chương trình CP-100, chuỗi công khai `MOC100`, áp cho hàng được chỉ định của nhà bán S1. Mỗi khách dùng tối đa một lượt của chương trình. Toàn chiến dịch có tối đa 100 lượt; mã và chiến dịch cùng giới hạn theo một lần chấp nhận giỏ, không nhân theo đơn con. Cửa sổ nhận lần mua mới kết thúc lúc 23:59 ngày 20/12 theo giờ Việt Nam; mốc kết thúc không thuộc khoảng nhận mới. Thời gian giữ của đơn chờ trả tiền được ghi riêng.

Quy tắc tiền: giảm cố định 100.000đ khi tiền hàng S1 đủ điều kiện từ 900.000đ, phân bổ theo tỷ trọng tiền hàng của tập hưởng. Không có thuế tách riêng trong ca này. Hàng của S2 không góp ngưỡng và không nhận giảm. Phí giao S1 30.000đ và S2 20.000đ không được hoàn trong nhánh trả hàng mẫu sau khi đã giao đủ; đây là giả định học tập, không khẳng định quyền áp dụng cho mọi trường hợp thực tế.

Vòng đời: giữ lượt lúc chấp nhận đơn trả trước; ghi dùng khi khoản thu thành công được xác nhận; chuyển từ giữ sang dùng không trừ lượt lần hai. Sau dùng, chỉ khôi phục khi **toàn bộ lượng nhận lợi ích của U1** đã hủy hoặc được chấp thuận trả và mọi nghĩa vụ hoàn tiền cho các lượng đó đã xác nhận thành công. Cho phép cộng dồn các lần trả hợp lệ để đạt toàn bộ. Trả một phần chưa đủ không khôi phục phân số lượt. Không tự xét lại ngưỡng để thu hồi giảm của hàng giữ lại.

Lượt được khôi phục về đúng khách K1, đúng các phạm vi mà U1 đã chiếm, giữ hạn gốc; không tự giữ trước cho một giỏ mới. Việc trả quỹ tài trợ được quản lý riêng, không lấy tiền hoàn hàng để tăng quỹ mã. Giả sử quỹ và các điều kiện khác còn đủ khi xét lần mua lại trong cửa sổ.

### 7.2. Giỏ và phân bổ đã được chấp nhận

| Dòng | Chào bán | Lượng | Đơn giá | Tiền trước mã | Giảm phân bổ | Thực trả tiền hàng |
|---|---|---:|---:|---:|---:|---:|
| L1 | Áo A, S1 | 2 chiếc | 300.000đ | 600.000đ | 60.000đ | 540.000đ |
| L2 | Túi B, S1 | 1 chiếc | 400.000đ | 400.000đ | 40.000đ | 360.000đ |
| L3 | Bình C, S2 | 1 chiếc | 200.000đ | 200.000đ | 0đ | 200.000đ |
| **Tổng** | | | | **1.200.000đ** | **100.000đ** | **1.100.000đ** |

Cơ sở ngưỡng là 1.000.000đ của L1 và L2, không phải 1.200.000đ toàn giỏ. Tổng phải trả gồm 1.100.000đ tiền hàng và 50.000đ phí, bằng **1.150.000đ**. L1 lưu hai suất tiền hàng, mỗi chiếc thực trả 270.000đ; L2 thực trả 360.000đ. Những suất tiền này là căn cứ của các lần trả sau mua.

Ngày 18/12, K1 gửi ý định P1, giỏ được chấp nhận thành O1 và giữ H1. Sau khi có bằng chứng thu thành công 1.150.000đ, H1 chuyển thành U1 đã dùng. Cửa hàng giao đủ mọi dòng. Không có khoản hoàn trước các sự kiện dưới đây.

### 7.3. Chuỗi trả hàng tiếp nối

Các bước T1–T3 dưới đây **cùng một chuỗi tiếp nối**, không phải ba nhánh độc lập. Mỗi bước chỉ xảy ra sau bước trước đã có kết quả tiền nêu trong bảng.

| Bước | Sự kiện được xác nhận | Tiền hoàn bổ sung | Trạng thái phạm vi U1 | Quyết định lượt |
|---|---|---:|---|---|
| T1 | Chấp thuận trả A-1; RF1 hoàn thành công | 270.000đ | Còn A-2 và B giữ lại | Không khôi phục; U1 vẫn có phần hưởng đang được giữ |
| T2 | Chấp thuận trả B; RF2 hoàn thành công | 360.000đ | Còn A-2 giữ lại | Không khôi phục; không suy 90% hay 2/3 lượt từ tiền/lượng |
| T3 | Chấp thuận trả A-2; RF3 hoàn thành công | 270.000đ | Không còn lượng hưởng của U1 được giữ | Đủ điều kiện khôi phục một lượt, tạo RS-U1 đúng một lần |

Sau T1, tổng hoàn thành công là 270.000đ; tổng tiền còn giữ theo giao dịch là 880.000đ. Sau T2, lũy kế hoàn là 630.000đ, còn giữ 520.000đ. Sau T3, lũy kế hoàn **900.000đ**, còn giữ **250.000đ**, gồm C 200.000đ và phí 50.000đ. Kiểm tra bảo toàn: `900.000 + 250.000 = 1.150.000đ`.

Khoản 100.000đ giảm giá không phải tiền khách đã trả nên không được cộng thêm vào tiền hoàn. Việc quyền mã được khôi phục một lượt cũng không tạo thêm khoản chi 100.000đ cho khách. C vẫn được giữ không chặn hoàn lượt trong **chính sách theo phạm vi U1** đã chốt. Nếu cửa hàng chọn chính sách theo toàn đơn thì kết quả khác và phải có ca nghiệm thu riêng.

### 7.4. Khi RF3 chưa rõ kết quả

Giả sử T3 đã chấp thuận nhận lại A-2 nhưng RF3 đang chờ hoặc mất phản hồi. Phạm vi hàng đã hết nhưng điều kiện tiền của chính sách mẫu chưa đạt. Kết quả là `RESTORATION_PENDING_FINANCIAL_RESULT`, không phải “đã có lượt mới”.

Một yêu cầu tra cứu hoặc đối soát phải nối tới cùng RF3 và nghĩa vụ hoàn A-2. Không phát thêm hoàn 270.000đ chỉ vì chờ lâu; cũng không khôi phục U1 trước rồi hy vọng khoản tiền sau sẽ khớp. Khi RF3 thành công được xác nhận, cùng RS-U1 hoàn tất. Nếu hoàn thất bại chắc chắn, nhánh xử lý tiền được tiếp tục theo quyền hạn và cùng nghĩa vụ, không mất dấu yêu cầu khôi phục đang chờ.

### 7.5. Đối chiếu các bộ đếm mà không xóa lịch sử

Ngay trước khôi phục, giả sử chiến dịch có tổng giới hạn 100, đang giữ 2 lượt của khách khác, số dùng ròng là 97, trong đó có U1. Chỗ trống về số lượng là `100 − 2 − 97 = 1`. K1 có một lượt đã dùng nên chưa thể mua lại bằng chương trình.

Sau RS-U1 thành công, đóng góp dùng ròng của U1 được đảo đúng một lần: số dùng ròng chiến dịch thành 96, đang giữ vẫn 2, chỗ trống thành 2. Phần đóng góp của U1 vào giới hạn mã và khách được cập nhật theo đúng hợp đồng; lịch sử U1 vẫn tồn tại. Không giải phóng H1 thêm lần nữa vì H1 đã chuyển sang dùng từ trước.

Nếu K1 dùng quyền lại cho U2, những yêu cầu phát lại của T1, T2, T3 hoặc RS-U1 chỉ trả kết quả đã có. Chúng không được mở một lượt thứ hai, không xóa giữ của U2 và không làm số dùng ròng của chiến dịch giảm tiếp. Khóa nghiệp vụ nằm ở **quyền khôi phục của U1**, không chỉ ở mã yêu cầu mạng của một lần thử.

### 7.6. Sản phẩm đầu ra: hồ sơ quyết định và bàn giao của O1

Bộ phân tích có thể bàn giao trực tiếp cho nghiệp vụ, phát triển, hỗ trợ và kiểm thử bằng hồ sơ sau. Đây là bản chốt **sau T3 và RF3 thành công**, giả sử vẫn trong cửa sổ chương trình; không dùng bản này để báo thành công khi RF3 còn chưa rõ.

| Trường quyết định | Giá trị chốt của ca O1 | Bằng chứng/đơn vị nhận bàn giao |
|---|---|---|
| Nguồn và chủ thể | CP-100 / MOC100 / K1 / O1 / U1; quyết định RS-U1 | Nhóm ưu đãi giữ liên kết U1, không định danh chỉ bằng chuỗi MOC100 |
| Phạm vi xét hết | A-1, A-2 của L1 và B của L2; L3/C không thuộc phạm vi | Nhóm đơn hàng lưu ảnh chụp phạm vi lúc nhận U1, không dựng lại từ danh mục hiện tại |
| Căn cứ hậu mãi | T1: A-1; T2: B; T3: A-2 đều được chấp thuận; lượng hưởng còn giữ bằng 0 | Vận hành trả hàng xác nhận theo từng phần lượng; không đếm trùng yêu cầu |
| Căn cứ tiền | RF1 = 270.000đ; RF2 = 360.000đ; RF3 = 270.000đ; cả ba thành công | Nhóm thanh toán lưu tham chiếu và kết quả; lũy kế hoàn 900.000đ |
| Kết quả quyền | Khôi phục 1 lượt từ U1 cho K1, không giải phóng lại H1; không cấp quyền bù | Nhóm ưu đãi lưu một kết quả có tác động cho U1 và các phạm vi giới hạn đã bị U1 chiếm |
| Đối soát | Dùng ròng chiến dịch 97 → 96; đang giữ vẫn 2; chỗ số lượng 1 → 2 | Kiểm thử đối chiếu với ảnh chụp bộ đếm ngay trước RS-U1, không cộng các nhánh độc lập |
| Ranh giới tiền | Đã thu 1.150.000đ = hoàn 900.000đ + còn giữ 250.000đ | Không thêm 100.000đ mệnh giá vào tiền hoàn; C và phí vẫn có căn cứ giữ riêng |
| Khả năng mua lại | Giữ hạn gốc; quyền không được giữ trước cho giỏ mới | Hỗ trợ thông báo đã xử lý U1; lần mua mới vẫn cần kiểm hạn, khóa, quỹ, lượt và tồn |

Các tiêu chí Given–When–Then sau nối đầu vào, quyết định và bằng chứng đầu ra. Chúng bổ sung cho bảng AC toàn bài, không thay thế hồ sơ tiền hoặc lịch sử quyền.

| Mã | Given — Cho trước | When — Khi | Then — Thì |
|---|---|---|---|
| GWT-01 | O1 đã thu 1.150.000đ, H1 chuyển thành U1 đúng một lần | T1 và RF1 thành công cho A-1 | Hoàn 270.000đ; U1 chưa được khôi phục vì A-2 và B còn giữ; không đổi phân bổ gốc |
| GWT-02 | T1 và T2 đã hoàn lũy kế 630.000đ; T3 nhận A-2 nhưng RF3 chưa rõ | Hai nguồn cùng báo phạm vi lượng đã hết | RS-U1 chờ kết quả tiền; không giảm dùng ròng, không phát khoản hoàn độc lập thứ hai |
| GWT-03 | RF1/RF2 thành công, RF3 còn chờ; mọi điều kiện khác đã đủ | RF3 = 270.000đ được xác nhận thành công | RS-U1 hoàn tất với tác động 1 lượt; lũy kế hoàn 900.000đ; dùng ròng 96 và giữ 2 trong ảnh chụp bộ đếm đã nêu |
| GWT-04 | RS-U1 đã hoàn tất; K1 đã giữ hoặc dùng quyền cho U2 | T3 hoặc kết quả RF3 gửi lại bằng mã thông điệp khác | Trả kết quả gắn U1, không thêm tiền/quyền và không thay giữ hoặc dùng của U2 |

**Điểm dừng ngoại lệ và người tiếp nhận:** Khi RF3 chưa rõ, nhóm thanh toán đối soát cùng nghĩa vụ RF3; nhóm ưu đãi giữ RS-U1 ở trạng thái chờ, còn hỗ trợ chỉ thông báo bước đang chờ. Khi đủ bằng chứng sau hạn gốc, hồ sơ vẫn giải thích kết quả xử lý lượt nhưng không ghi rằng khách đang có mã dùng được. Đề nghị quyền bù, nếu có, chuyển chủ chương trình phê duyệt riêng, không tự mở hạn CP-100.

### 7.7. Vì sao chọn các ranh giới thiết kế này?

1. **Gắn với U1 thay vì từng đơn con hoặc lần hoàn tiền:** O1 có nhiều dòng và ba đợt trả nhưng chỉ tiêu thụ một lượt; cùng một nguồn quyền ngăn việc tách kiện, gửi lại hoặc đổi mã thông điệp nhân thành nhiều quyền.
2. **Lưu phần lượng và phân bổ gốc:** A-1 và A-2 có thực trả xác định, còn C nằm ngoài phạm vi. Nhờ đó vừa tính đúng 270.000đ cho mỗi A, vừa biết đã trả hết tập hưởng mà không ép khách trả C hay tính lại ngưỡng trên giỏ sau trả.
3. **Tách quyết định hàng, tiền và quyền:** Chính sách mẫu yêu cầu tiền thành công nên RS-U1 phải chờ RF3; sự tách biệt giúp vận hành xử lý tiền chưa rõ mà không tạo thêm chi tiền hoặc báo quyền thành công sai thời điểm. Đây là lựa chọn của ca mẫu, không phải quy tắc bắt buộc cho mọi cửa hàng.
4. **Tách khôi phục lịch sử khỏi lần mua mới:** Hoàn lượt không giữ chỗ hàng hay kéo dài hạn. Kiểm tra lại lần mua mới bảo vệ người đang tranh chiếc cuối, đồng thời tránh hứa một ưu đãi mà hạn, quỹ hoặc giới hạn hiện hành không cho phép nhận.

## 8. Các nhánh độc lập để chốt ranh giới chính sách

### 8.1. Hủy trước dùng: giải phóng chứ không đảo dùng

Nhánh A độc lập với ca O1: K2 có đơn O2 đã giữ H2, chưa thu thành công, chưa có lần dùng U2. Đơn được hủy trước hạn, không còn lần thanh toán có khả năng thành công chưa được xử lý theo hợp đồng. H2 được giải phóng một lần; số dùng ròng không đổi. Sự kiện hủy và tác vụ hết hạn cùng đến không được giải phóng hai lần.

Nếu sau khi O2 đã kết thúc lại có tiền đến, phải ghi nhận tiền thực tế và xử lý theo nhánh tiền đến muộn. Không tự phục hồi O2, không giành lại lượt đã cấp cho người khác và không gọi khoản đó là thanh toán đúng hạn chỉ vì yêu cầu ban đầu đã gửi sớm. Việc hoàn khoản đến muộn không có nghĩa có thêm một lượt mã để trả; H2 đã giải phóng rồi.

### 8.2. Hủy một phần sau dùng

Nhánh B độc lập: O3 đã thu đủ tiền theo đúng phân bổ của ca O1 nhưng chưa giao. Cửa hàng không thể cung cấp một A, các phần còn lại tiếp tục. Theo chính sách mẫu bảo lưu ưu đãi phần giữ, tiền hàng A bị hủy là 270.000đ; chính sách phí được xét riêng theo sự kiện trước giao, không mượn giả định phí không hoàn sau giao để kết luận.

U3 không được khôi phục vì còn một A và B thuộc phạm vi nhận lợi ích. Khoản hủy này phải nằm trong hồ sơ lượng của U3 để nếu sau đó các phần còn lại cũng kết thúc hợp lệ, toàn bộ phạm vi có thể được đánh giá lại. Không cấp mã mới mỗi lần một nhóm kho báo thiếu hàng.

### 8.3. Hủy hết sau dùng nhưng chưa hoàn tiền xong

Nhánh C độc lập: toàn bộ lượng hưởng của U4 bị hủy hợp lệ sau thu tiền. Cửa hàng đã lập đủ nghĩa vụ tiền nhưng một khoản còn chờ kết quả. Theo chính sách mẫu, RS-U4 chờ, không khôi phục ngay ở thời điểm bấm nút hủy.

Một cửa hàng khác có thể chọn khôi phục quyền ngay sau quyết định hủy có thẩm quyền mà không chờ tiền, nhằm phục vụ mua lại sớm. Khi đó phải ghi rõ đây là chính sách khác, kiểm soát giới hạn và rủi ro riêng; không áp nhầm điều kiện chờ tiền của ca mẫu. Điều không được phép là để hai nhóm vận hành dùng hai mốc khác nhau cho cùng chương trình mà không có quy tắc.

### 8.4. Hết hạn hoặc khóa chương trình

Nhánh D độc lập: U5 đủ điều kiện hoàn lượt vào ngày 21/12, sau cửa sổ nhận mới của mã gốc. Hệ thống có thể ghi kết quả đảo quyền theo lịch sử để đối soát, nhưng khả năng nhận một lần mua mới vẫn bằng không vì điều kiện thời gian không đạt. Thông báo cần phân biệt “đã xử lý lượt gốc” với “mã còn dùng được”.

Nếu chủ chương trình cho quyền bù bảy ngày, phải cấp và theo dõi theo hợp đồng quyền bù, không sửa hạn CP-100 cho tất cả khách. Nếu chương trình bị khóa vì nguyên nhân vận hành, khôi phục lịch sử không tự gỡ khóa. Nếu ngân sách hết, quyền đã khôi phục không bảo đảm một lần mua mới sẽ có tiền tài trợ.

### 8.5. Trả hàng bị từ chối hoặc quyết định được sửa

Khách yêu cầu trả toàn bộ không đồng nghĩa đã trả toàn bộ. Khi kiểm tra chỉ nhận hai trong ba món, đánh giá dựa trên lượng được chấp thuận. Nếu quyết định sau đó được xem xét lại, phải có phiên bản và căn cứ mới; sự kiện cũ đến muộn không được ghi đè kết quả mới.

Nếu RS-U1 đã hoàn tất và khách đã dùng cho một đơn mới, không tự âm thầm thu hồi lượt đang được giữ hoặc sửa tiền đơn mới vì hồ sơ cũ được chỉnh. Trường hợp cần khắc phục phải đi quy trình điều chỉnh riêng có người chịu trách nhiệm và điều kiện giao tiếp rõ. Lịch sử bất biến về quyết định đã thực hiện là đầu vào để xử lý, không phải dữ liệu được xóa cho đẹp bộ đếm.

## 9. Đồng thời, gửi lại và khôi phục đúng một lần

### 9.1. Nhiều sự kiện cùng chứng minh đủ điều kiện

Một đơn có thể nhận kết quả hủy từ vận hành, xác nhận nhập hàng từ kho và kết quả hoàn từ bên tiền trong những thứ tự khác nhau. Khi sự kiện cuối cùng cần thiết xuất hiện, hệ thống đánh giá lại điều kiện tổng hợp của U1. Hai tiến trình cùng thấy “đủ” không được tạo hai RS-U1 có tác động độc lập.

Bất biến quan trọng là: tổng quyền đã khôi phục cho U1 không vượt quyền U1 thực sự có thể trả. Với một lượt nguyên, kết quả là 0 hoặc 1. Một mã yêu cầu mới không biến cùng nghĩa vụ khôi phục thành lần việc mới. Nhật ký phải đủ để biết đây là gửi lại cùng kết quả, bằng chứng bổ sung hay một quyết định điều chỉnh khác.

### 9.2. Khôi phục và mua lại tranh cùng giới hạn

Sau khôi phục, một khách có thể mở hai phiên và đặt cùng lúc; người khác cũng có thể tranh chỗ chiến dịch vừa được giải phóng. Khôi phục không phải giữ trước cho người vừa được hoàn. Khi lần mua mới được xét:

- Kiểm tra đúng khách, mã, chiến dịch, thời gian và phiên bản giỏ.
- Kiểm tra đồng thời các giới hạn bắt buộc, quỹ còn đủ và tồn của từng dòng.
- Nếu chấp nhận thì liên kết một giữ mới với một ý định mua mới.
- Nếu không đủ thì trả lý do có thật, không thu tiền theo phương án giảm không được giữ.
- Nếu kết quả chưa rõ, tra lại cùng ý định trước khi tạo lần mua mới.

Giả sử một quyền của K1 chỉ đủ một lần nhưng hai giỏ đều đang hiển thị giảm. Tối đa một giỏ được giữ quyền mới. Nếu chiếc cuối của A lại thuộc khách khác, giỏ không được nhận theo chính sách nguyên giỏ phải không để lại lượt giữ treo. Không coi kiểm tra mã riêng rẽ thành công là bằng chứng cả đơn đã có đủ hàng.

### 9.3. Hai yêu cầu hậu mãi chồng phần lượng

Một A không thể đồng thời là lượng của hai yêu cầu hoàn tiền độc lập chưa được điều phối. Cần nối yêu cầu hủy, trả và hoàn tới cùng phần lượng gốc; phần đã được chấp thuận hoặc đang xử lý phải được trừ khỏi phần còn có thể yêu cầu theo hợp đồng.

Đây cũng là điều kiện để biết toàn bộ phạm vi U1 đã kết thúc thật sự. Nếu cộng số lượng trả từ hai yêu cầu trùng nhau, hệ thống có thể tưởng đã trả đủ hai A dù chỉ nhận lại một. Đối chiếu phải dựa trên lượng gốc và trạng thái được xác nhận, không chỉ tổng các bản ghi yêu cầu.

## 10. Hồ sơ quyết định và luồng bàn giao

### 10.1. Hồ sơ đủ để giải thích một kết quả

| Nhóm dữ liệu | Nội dung cần có | Câu hỏi kiểm chứng |
|---|---|---|
| Nguồn quyền | Chương trình, mã/bí danh, quyền cấp, khách, U1/H1 | Đang trả đúng quyền của ai? |
| Chính sách | Bản áp dụng, đơn vị lượt, phạm vi xét hết, nguyên nhân, mốc kết thúc | Vì sao ca này được hoặc chưa được khôi phục? |
| Phạm vi gốc | Dòng, SKU, chào bán, nhà bán, lượng và tập vai trò | Có đang lấy nhầm hàng ngoài phạm vi? |
| Lượng hậu mãi | Hủy/nhận trả được chấp thuận, còn giữ, yêu cầu đang chờ | Đã hết đúng phần lượng hay mới có yêu cầu? |
| Tiền | Thực trả phân bổ, nghĩa vụ hoàn, tham chiếu và kết quả | Khoản hoàn đúng bao nhiêu và đã thành công chưa? |
| Quyền giữ/dùng | Đóng góp gốc và kết quả giải phóng/đảo theo từng giới hạn | Có giảm hai lần hoặc bỏ sót giới hạn? |
| Khôi phục | Mã RS, kết quả đã thực hiện, hạn, quyền gốc hay quyền bù | Khách thật sự có thể mua lại theo quyền nào? |
| Chống lặp | Liên kết sự kiện, ý định, nội dung và phiên bản quyết định | Đây có phải tác động đã được thực hiện? |
| Vận hành | Người/phạm vi duyệt, lý do, mốc cập nhật tiếp theo | Ai xử lý khi bằng chứng hoặc kết quả chưa rõ? |

Không cần lưu dư dữ liệu nhạy cảm để giải thích quyền mã. Khi hỗ trợ khách, chỉ công bố phần thông tin khách được xem; không tiết lộ danh tính người khác đang giữ lượt hoặc lý do nội bộ không được phép công bố.

### 10.2. Luồng đánh giá

```mermaid
flowchart TD
    A["Nhận sự kiện hủy, trả hoặc kết quả tiền"] --> B["Xác định quyền gốc, phần lượng và phiên bản"]
    B --> C{"Đã xử lý cùng tác động?"}
    C -- "Có" --> D["Trả kết quả đã có, không đổi bộ đếm"]
    C -- "Chưa" --> E{"Chỉ có giữ chưa dùng?"}
    E -- "Có" --> F{"Lần mua đã kết thúc đủ điều kiện?"}
    F -- "Có" --> G["Giải phóng giữ đúng một lần"]
    F -- "Chưa" --> H["Giữ trạng thái chờ và lý do có thật"]
    E -- "Đã dùng" --> I["Đánh giá chính sách và toàn bộ phạm vi U gốc"]
    I --> J{"Đủ bằng chứng và các mốc bắt buộc?"}
    J -- "Chưa" --> H
    J -- "Đủ" --> K["Khôi phục quyền U gốc tối đa một lần"]
    K --> L["Xét hạn và khóa hiện hành để thông báo khả năng dùng"]
    L --> M["Mua lại là ý định mới, kiểm mã, quỹ và tồn riêng"]
    G --> N["Lưu bằng chứng; tiền và hàng theo vòng đời riêng"]
    M --> N
    H --> N
```

Sơ đồ không có nhánh “hoàn tiền xong thì cộng thêm tiền giảm”. Nó cũng không có nhánh từ phản hồi cũ sang mở lại đơn đã kết thúc. Kiểm tra kỹ các điểm này khi chuyển sơ đồ thành bảng trạng thái hoặc kịch bản vận hành.

## 11. Tiêu chí nghiệm thu có thể quan sát

Các tiêu chí dùng chính sách và dữ liệu mẫu, trừ khi nêu một nhánh độc lập. Nhóm kiểm thử cần thu bằng chứng cả quyền, lượng và tiền, không chỉ ảnh chụp thông báo.

| Mã | Cho trước và hành động | Kết quả cần quan sát |
|---|---|---|
| AC01 | Giỏ chỉ xem trước mã rồi bị bỏ | Không có giữ/dùng/khôi phục phát sinh; không có tiền hoàn |
| AC02 | H1 chưa dùng, đơn được hủy dứt điểm | Giữ giảm một lần, dùng ròng không đổi; gửi lại không giải phóng thêm |
| AC03 | Một lần thử tiền thất bại, đơn vẫn có hạn đổi phương thức | Quyền chưa tự mất nếu hợp đồng còn giữ; phản hồi không gọi là đã dùng |
| AC04 | H1 chuyển sang dùng khi thu thành công, kết quả thu gửi lặp | Một U1; chuyển giữ sang dùng không trừ tổng khả dụng hai lần |
| AC05 | U1 đã dùng, khách mới gửi yêu cầu hủy | Chưa khôi phục chỉ vì đã nhận yêu cầu; giữ trạng thái chờ rõ ràng |
| AC06 | T1 của O1 hoàn A-1 thành công | Hoàn 270.000đ, chưa trả lượt; U1 còn A-2 và B |
| AC07 | Tiếp T2 hoàn B thành công | Hoàn bổ sung 360.000đ, lũy kế 630.000đ; chưa trả lượt vì còn A-2 |
| AC08 | Tiếp T3 nhận A-2 nhưng RF3 chưa rõ | Chưa khôi phục theo chính sách mẫu; không tạo hoàn mới độc lập |
| AC09 | RF3 xác nhận thành công | Lũy kế hoàn hàng 900.000đ; còn giữ 250.000đ; đúng một RS-U1 |
| AC10 | C của S2 vẫn được giữ sau T3 | Không chặn khôi phục vì C ngoài phạm vi U1 theo hợp đồng mẫu |
| AC11 | Chỉ C bị trả trong nhánh độc lập, A/B còn giữ | Không hoàn lượt U1; nghĩa vụ tiền của C xử lý riêng |
| AC12 | T1–T3 và RS-U1 được gửi lại theo thứ tự khác | Không tăng hoàn lũy kế hoặc số quyền đã trả; kết quả cuối nhất quán |
| AC13 | U1 đã khôi phục rồi khách dùng cho U2; sự kiện cũ U1 đến | Không xóa giữ/dùng U2; không tạo quyền thứ hai từ U1 |
| AC14 | Hai phiên K1 mua lại cùng lúc khi một quyền khả dụng | Tối đa một giữ mới; nếu giữ tồn không đủ thì không để lượt treo ngoài chính sách |
| AC15 | Khôi phục đủ điều kiện sau cửa sổ mã gốc đã đóng | Lịch sử xử lý đúng nhưng không báo mã đang dùng được; không tự gia hạn/cấp bù |
| AC16 | Lượt được khôi phục nhưng quỹ hoặc khóa chương trình không cho nhận mới | Không nhận giao dịch giảm mới; giải thích điều kiện hiện hành, không sửa tiền O1 |
| AC17 | Hai yêu cầu trả chồng cùng A-1 | Không cộng trùng lượng để kết luận trả hết; không hoàn tiền hoặc quyền vượt gốc |
| AC18 | H2 đã hết hạn và giải phóng, sau đó nhận tiền muộn trong nhánh độc lập | Ghi tiền thực đến, không phục hồi đơn/giành lượt; đối soát hoàn cùng nghĩa vụ, không trả lượt lần nữa |

Ngoài bảng này, nếu chương trình phân biệt nguyên nhân hủy, cấp quyền bù hoặc dùng một mốc ghi lượt khác cho COD, phải có dữ kiện đối chứng cho từng nhánh. Không gán nhãn “đã kiểm COD” cho bộ ca chỉ có thu trước.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả cụ thể | Cách đặc tả đúng hơn |
|---|---|---|
| Hủy bất kỳ dòng nào là trả toàn lượt | Một lần mua hưởng mã nhiều lần qua các nhánh hậu mãi | Chốt đơn vị và phạm vi xét hết; theo dõi lượng gốc |
| Hoàn 30% tiền thì hoàn 0,3 lượt | Tự tạo đơn vị quyền chương trình không có | Tách lượt nguyên khỏi tiền; chỉ chia khi hợp đồng cấp quyền chia nhỏ |
| Giải phóng giữ đồng thời giảm dùng | Làm tăng khả dụng hai lần | Phân biệt trạng thái gốc và loại tác động |
| Trả hàng là xét lại ngưỡng giỏ mới | Thu hồi ưu đãi hoặc hoàn sai thực trả | Dùng phân bổ và chính sách sau mua đã cam kết |
| Cộng mệnh giá mã vào tiền hoàn | Hoàn vượt tiền khách đã trả | Tiền hàng hoàn từ thực trả; quyền mã theo vòng đời riêng |
| Nhìn trạng thái đơn con để hoàn lượt | Đơn tách tạo nhiều quyền hoặc bỏ sót phần còn hưởng | Quy chiếu về lần sử dụng gốc U1 |
| Yêu cầu hủy/trả được xem là kết quả cuối | Khôi phục quyền khi hàng vẫn được giữ hoặc giao | Dùng sự kiện có thẩm quyền và mức chấp thuận thực tế |
| Gửi lệnh hoàn là đã hoàn | Khách nhận thông tin sai, có nguy cơ nhân yêu cầu tiền | Theo dõi nghĩa vụ, tham chiếu và bằng chứng kết quả |
| Mỗi sự kiện mới được phép tạo một RS mới | Gửi lại từ hệ thống khác vẫn hoàn nhiều lượt | Chống lặp theo tác động và quyền gốc, không chỉ mã gói tin |
| Hoàn lượt là tự gia hạn mã | Mở rộng thời gian và ngân sách chưa được phê duyệt | Giữ hạn gốc hoặc mô hình hóa quyền bù riêng |
| Lấy tiền hoàn hàng để cộng vào quỹ ưu đãi | Quỹ tăng bằng cả tiền khách đã trả thay vì phần tài trợ | Tách quỹ, lượt, tồn và tiền khách bằng quy tắc đối soát riêng |
| Sự kiện cũ của U1 được xóa lượt dùng hiện tại | U2 đang hợp lệ mất quyền hoặc khách dùng vượt giới hạn | Lưu chuỗi sử dụng/khôi phục theo từng quyền gốc và phiên bản |

## Bài thực hành

Mỗi bài dưới đây độc lập với các bài khác và với chuỗi O1, trừ khi đề nói rõ các bước trong cùng bài tiếp nối. Không mang số tiền đã hoàn hoặc bộ đếm của một bài sang bài khác.

### Bài 1. Giải phóng giữ hay khôi phục dùng?

Một mã có giới hạn chiến dịch 10 lượt. Trước các nhánh độc lập, đang giữ 2, đã dùng ròng 7, còn 1 chỗ theo số lượng. Chính sách giữ lúc nhận đơn, ghi dùng khi thu thành công. Đơn chưa dùng chỉ giải phóng sau khi đã kết thúc hợp lệ. Một lượt đã dùng chỉ khôi phục khi toàn bộ phạm vi nhận lợi ích kết thúc và tiền liên quan hoàn thành công. Không gia hạn mã.

1. Nhánh A: một trong hai đơn đang giữ được hủy dứt điểm trước thu. Sau đó sự kiện hủy gửi lại và tác vụ hết hạn cùng đến. Nêu các bộ đếm cuối.
2. Nhánh B: một lần thử tiền thất bại nhưng đơn vẫn còn hạn chọn phương thức khác. Có đủ căn cứ giải phóng không?
3. Nhánh C: một trong bảy lượt đã dùng có toàn bộ phạm vi bị hủy; nghĩa vụ hoàn còn đang chờ kết quả. Nêu kết quả quyền hiện tại và sau khi tiền xác nhận thành công.
4. Nhánh D: mới có ý định nhập mã, chưa giữ. Khách xóa giỏ. Có cần phát sự kiện trả lượt có tác động bộ đếm không?

<details>
<summary>Tự đối chiếu bài 1</summary>

1. Nhánh A: đang giữ từ 2 xuống 1, dùng ròng vẫn 7, chỗ còn là `10 − 1 − 7 = 2`. Chỉ giải phóng giữ một lần; các sự kiện tiếp theo trả kết quả đã có.
2. Nhánh B: chưa đủ. Cần biết lần mua đã kết thúc và quyền giữ không còn được bảo lưu. Một lần thử tiền thất bại không tự chấm dứt mọi quyền.
3. Nhánh C: hiện tại giữ 2, dùng ròng 7, còn 1; quyết định khôi phục đang chờ điều kiện tiền. Khi xác nhận hoàn thành công và mọi điều kiện khác đủ, đảo một dùng: giữ 2, dùng ròng 6, còn 2. Đây không phải giải phóng thêm một giữ.
4. Nhánh D: không có giữ hoặc dùng cần trả. Có thể lưu sự kiện thao tác cho đúng mục đích, nhưng không tạo thay đổi khả dụng giả.

</details>

### Bài 2. Trả một phần, phạm vi ưu đãi và hạn gốc

Cửa hàng bán hai A giá 300.000đ/chiếc và một B giá 400.000đ của S1; một C giá 200.000đ của S2. Mã giảm 100.000đ cho tập S1 từ 900.000đ, phân bổ A 60.000đ và B 40.000đ. C không góp và không hưởng. Phí giao tổng 50.000đ đã thực hiện, không hoàn trong tình huống mẫu. Đơn đã thu 1.150.000đ và giao đủ. Không có thuế tách, khoản hoàn hay điều chỉnh nào khác.

Chính sách: một lượt nguyên, xét toàn bộ **lượng nhận lợi ích của lần dùng**, bảo lưu giảm của phần giữ, khôi phục sau khi trả được chấp thuận và các khoản tiền tương ứng hoàn thành công. Giữ hạn mã gốc. Các bước 1–3 tiếp nối nhau:

1. Khách trả một A, khoản hoàn xác nhận thành công. Tính tiền hoàn, còn giữ và quyết định lượt.
2. Sau đó trả B, khoản hoàn thành công. Tính tiền bổ sung, lũy kế và quyết định lượt.
3. Cuối cùng trả A còn lại, khoản hoàn thành công. C vẫn giữ. Tính tiền bổ sung, lũy kế, còn giữ và số lượt được khôi phục.
4. Nếu bước 3 xảy ra sau khi mã gốc đã hết cửa sổ nhận mới, có thể hứa khách dùng mã ngay không? Có được tự cộng 100.000đ vào tiền hoàn thay mã không?
5. Nếu chương trình lại quy định xét **toàn đơn** và cần mọi lượng đều kết thúc, kết quả ở bước 3 khác chỗ nào?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Một A thực trả `540.000 / 2 = 270.000đ`. Hoàn 270.000đ, còn giữ 880.000đ. Còn A và B trong phạm vi nên chưa trả lượt.
2. Hoàn bổ sung B 360.000đ, lũy kế 630.000đ, còn giữ 520.000đ. Vẫn còn một A, chưa trả lượt.
3. Hoàn bổ sung 270.000đ, lũy kế 900.000đ, còn giữ 250.000đ gồm C và phí. Đủ toàn phạm vi nhận lợi ích, khôi phục tối đa một lượt. Kiểm `900.000 + 250.000 = 1.150.000đ`; không hoàn thêm mệnh giá mã.
4. Không hứa dùng ngay: khôi phục lịch sử không vượt hạn gốc hoặc khóa hiện hành. Không tự quy mã thành tiền. Nếu có quyền bù thì phải áp đúng hợp đồng bù được duyệt.
5. Nếu xét toàn đơn, C còn giữ khiến điều kiện toàn đơn chưa đạt, nên bước 3 chưa khôi phục. Tiền hoàn hàng vẫn theo phân bổ đã nêu; đổi phạm vi lượt không tự thay số tiền thực trả lịch sử.

</details>

### Bài 3. Khôi phục một lần nhưng mua lại không được hứa hai lần

Một khách K có lượt U7 đã dùng, nay đủ điều kiện khôi phục. Lúc đó chiến dịch giới hạn 20, đang giữ 1, dùng ròng 18 gồm U7; còn 1 chỗ về số lượng. Mã và chương trình còn hạn. Quy tắc một lượt cho mỗi khách được áp trên cả lượng đang giữ còn hiệu lực và lượng dùng ròng. Quỹ còn đủ cho một giao dịch dùng mã; tồn A khả dụng chỉ còn một chiếc. Lần mua lại yêu cầu một A và một B, mua nguyên giỏ; nếu không giữ được A thì không nhận đơn và không giữ lượt treo.

1. Hai kết quả hậu mãi khác nhau cùng đến, đều chứng minh U7 đã đủ điều kiện. Nêu số dùng ròng và khả dụng sau xử lý, giới hạn số kết quả khôi phục có tác động.
2. K mở hai phiên đặt lại cùng lúc bằng hai ý định khác nhau. Một khách khác cũng tranh A. Nêu bất biến phải giữ về lượt và tồn, không giả định ai thắng.
3. Một ý định của K đã thành công nhưng bị mất phản hồi; K gửi lại cùng định danh và nội dung. Nêu kết quả cần trả và những tác động không được lặp.
4. Sau khi K đã dùng quyền cho U8, hệ thống nhận lại toàn bộ sự kiện của U7 bằng mã thông điệp mới. Có được giảm thêm bộ đếm dùng hoặc hủy giữ của U8 không?
5. Nếu tiền của một đơn cũ đến sau khi quyền giữ đã hết hạn và được cấp cho người khác, có được tự kéo lượt về để phục hồi đơn cũ không?
6. Nhánh đối chứng độc lập với các ý 1–4: giả sử U7 chưa được khôi phục vì một khoản hoàn 270.000đ còn chưa rõ kết quả, nhưng khoản này bị yêu cầu lại bằng định danh khác. Nêu cách bảo vệ tiền và điều kiện khôi phục theo chính sách chờ tiền.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Đảo U7 tối đa một lần: dùng ròng từ 18 xuống 17, giữ vẫn 1, chỗ còn theo số lượng là `20 − 1 − 17 = 2`. Có thể có nhiều bằng chứng, nhưng chỉ một tác động khôi phục của U7. Quỹ và tồn vẫn là các giới hạn độc lập, không suy từ hai chỗ còn rằng nhận được hai đơn.
2. K chỉ có tối đa một quyền giữ/dùng mới theo giới hạn khách; A chỉ được cam kết tối đa một chiếc trên mọi người tranh. Nếu khách khác lấy A hoặc một phiên K đã giữ A, các yêu cầu còn lại không được nhận nguyên giỏ. Yêu cầu thất bại không để lượt hay quỹ treo ngoài chính sách.
3. Trả lại cùng kết quả chấp nhận và mã đơn, kèm trạng thái hiện tại phù hợp. Không thêm đơn, giữ tồn, giữ lượt, ghi dùng hay thu tiền lần nữa; không tự gia hạn chỉ vì gửi lại.
4. Không. U7 đã có RS hoàn tất; các sự kiện trùng không phải quyền khôi phục mới. U8 có vòng đời riêng, không bị sự kiện cũ của U7 xóa hoặc sửa.
5. Không. Ghi nhận tiền thực đến, giữ lịch sử kết thúc và xử lý nghĩa vụ tiền đến muộn. Phục hồi đơn hoặc cấp quyền thay thế nếu cần phải là quyết định riêng phù hợp chính sách, không giành quyền đã cam kết cho giao dịch khác.
6. Định danh mạng mới không xóa liên kết tới cùng phần lượng và nghĩa vụ hoàn 270.000đ. Tra cứu/đối soát kết quả cũ, không tạo thêm chi tiền độc lập. Theo chính sách chờ tiền, quyết định khôi phục vẫn chờ đến khi có bằng chứng hoàn thành công và các điều kiện khác đầy đủ.

</details>

### Bài 4. Thiết kế hồ sơ bàn giao khi trả bị từ chối rồi đổi quyết định

Tình huống này độc lập hoàn toàn với O1 và U7. Khách K9 có đơn O9 đã thu **660.000đ**, gồm hai P giá 240.000đ/chiếc, một Q giá 120.000đ, một R giá 100.000đ và phí giao 20.000đ. Mã giảm 60.000đ cho tập P/Q có tiền hàng từ 600.000đ; R không góp ngưỡng và không nhận giảm. Phân bổ gốc cho hai P là 48.000đ, cho Q là 12.000đ; mỗi P chịu giảm bằng nhau. Không có thuế tách, khoản hoàn hay điều chỉnh nào khác; hàng đã giao đủ, phí giao không hoàn trong ca mẫu.

U9 là một lượt nguyên theo tập nhận lợi ích P/Q. Chính sách bảo lưu giảm cho phần giữ, chỉ khôi phục khi mọi lượng hưởng được chấp thuận hủy/trả và tiền tương ứng hoàn thành công. Giữ hạn gốc, hết cửa sổ nhận mới lúc **18:00 ngày 22/12 theo giờ Việt Nam**, mốc này không thuộc khoảng nhận mới; không tự cấp bù. Bốn giai đoạn sau tiếp nối nhau:

- D1: Ngày 21/12, trả P-1 và Q được chấp thuận, các khoản hoàn tương ứng thành công. Yêu cầu trả P-2 bị từ chối, K9 vẫn giữ P-2 và R.
- D2: Ngày 22/12 lúc 17:50, khiếu nại P-2 được duyệt ở phiên bản quyết định mới, hàng được chấp thuận trả nhưng khoản hoàn RF9-P2 chưa rõ kết quả.
- D3: Ngày 23/12, RF9-P2 xác nhận thành công, mọi điều kiện hậu mãi khác đã đủ; K9 vẫn giữ R.
- D4: Sau D3, kết quả cũ từ chối P-2 và thông báo hoàn RF9-P2 cùng được gửi lại bằng các mã thông điệp mới.

Yêu cầu đầu ra:

1. Lập bảng D1–D4 ghi lượng hưởng còn giữ, tiền hoàn thành công lũy kế, tiền còn giữ và kết quả quyền. Phân biệt tiền còn giữ trong lúc chờ với khoản cửa hàng được giữ cuối cùng.
2. Viết hồ sơ bàn giao gồm U9, phiên bản căn cứ, phần lượng, tham chiếu RF9-P2, người/bộ phận theo dõi và điều kiện đóng việc; không cần dữ liệu nhận diện nhạy cảm ngoài mã khách.
3. Viết ba tiêu chí Given–When–Then cho D2, D3 và D4; chỉ rõ vì sao không được dùng sự kiện từ chối cũ để ghi đè quyết định mới.
4. Soạn một câu thông báo cho K9 sau D3, không hứa mã còn dùng được và không đổi mệnh giá 60.000đ thành khoản hoàn tiền.

<details>
<summary>Tự đối chiếu bài 4</summary>

**1. Tính tiền và quyết định:** Mỗi P thực trả `240.000 − 48.000 / 2 = 216.000đ`; Q thực trả 108.000đ. U9 giảm 60.000đ không phải tiền đã thu của khách.

| Giai đoạn | Lượng hưởng còn giữ | Hoàn thành công lũy kế | Tiền còn giữ theo giao dịch | Kết quả quyền |
|---|---|---:|---:|---|
| D1 | P-2; yêu cầu trả bị từ chối nên chưa được tính đã trả | 324.000đ | 336.000đ | Chưa khôi phục vì chưa hết tập hưởng |
| D2 | 0 theo quyết định trả được chấp thuận mới | 324.000đ | 336.000đ, trong đó 216.000đ thuộc nghĩa vụ hoàn chưa rõ | Chờ RF9-P2; chưa khôi phục theo chính sách tiền |
| D3 | 0 | 540.000đ | 120.000đ gồm R 100.000đ và phí 20.000đ | Xử lý khôi phục lịch sử tối đa một lượt từ U9, nhưng không có khả dụng nhận mới vì hạn gốc đã qua |
| D4 | Không đổi theo quyết định có thẩm quyền mới nhất | 540.000đ | 120.000đ | Không thêm tiền/quyền, không ghi đè quyết định mới bằng thông báo cũ |

Ở D1 và D2 đều kiểm được `324.000 + 336.000 = 660.000đ`, nhưng không được gọi toàn bộ 336.000đ ở D2 là doanh thu được giữ cuối cùng. Ở D3 kiểm `540.000 + 120.000 = 660.000đ`. R ngoài tập hưởng không chặn kết quả U9.

**2. Hồ sơ bàn giao tối thiểu:** Liên kết O9/K9/U9 với P-1/P-2/Q và phân bổ đã nhận; giữ bản từ chối P-2 cùng bản xét lại có thứ tự/hiệu lực và người duyệt. Gắn RF9-P2 với đúng nghĩa vụ 216.000đ; nhóm thanh toán theo dõi và cung cấp kết quả có thẩm quyền, nhóm ưu đãi đóng RS-U9 một lần khi mọi điều kiện đủ. Hồ sơ ghi hạn 22/12 lúc 18:00, không tự cấp bù; hỗ trợ chỉ thông báo khả năng dùng thực tế. Đóng việc khi đối soát lượng, tiền, tác động lượt và thông báo đều có kết quả lưu được, không chỉ khi nút hoàn đã bấm.

**3. Ba tiêu chí mẫu:**

- Given D1 cùng quyết định xét lại hợp lệ; When D2 chấp thuận P-2 nhưng RF9-P2 chưa rõ; Then ghi hết lượng hưởng, giữ khôi phục ở trạng thái chờ tiền và không tạo nghĩa vụ hoàn độc lập khác.
- Given mọi lượng hưởng đã được chấp thuận trả và chỉ RF9-P2 còn chờ; When xác nhận RF9-P2 thành công ngày 23/12; Then hoàn lũy kế 540.000đ, xử lý U9 tối đa một lần, không tự gia hạn hoặc cấp mã bù.
- Given bản xét lại đã có hiệu lực và RS-U9 đã xử lý; When D4 nhận thông báo từ chối cũ cùng xác nhận tiền trùng; Then không đảo lại bản xét mới, không phát thêm tiền hoặc quyền. Thứ tự đến không quyết định thẩm quyền của bản nghiệp vụ.

**4. Thông báo gợi ý:** “Đơn O9 đã được hoàn tổng cộng 540.000đ cho phần hàng trả; lượt gốc đã được xử lý theo chính sách nhưng mã đã hết hạn nên không dùng được cho đơn mới.” Câu này tách tiền thật khỏi trạng thái lượt, không tự hứa hỗ trợ chưa được duyệt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không được lấy tỷ lệ tiền hoàn để tính tỷ lệ lượt được khôi phục với chương trình một lượt nguyên?
2. Một hàng chỉ góp ngưỡng nhưng không nhận giảm có luôn phải trả hết trước khi khôi phục lượt không? Căn cứ nào quyết định?
3. “Đã xử lý khôi phục U gốc” và “mã hiện có thể dùng cho đơn mới” khác nhau ở những điều kiện nào?
4. Vì sao chống lặp chỉ theo mã thông điệp không đủ khi kho, vận hành và thanh toán cùng gửi bằng chứng cho một lần dùng?
5. Khách được khôi phục một lượt có được ưu tiên chiếc hàng cuối trước người mua khác không, nếu hợp đồng không có quyền giữ trước?
6. Hồ sơ cần phân biệt điều gì giữa “đã gửi yêu cầu hoàn”, “kết quả chưa rõ” và “hoàn thành công” để áp đúng chính sách chờ tiền?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Tiền là nghĩa vụ gắn với phần lượng và phân bổ thực trả, còn lượt là đơn vị quyền theo hợp đồng. Một phần tiền được hoàn không tạo đơn vị 0,3 lượt nếu chương trình chỉ có 0 hoặc 1 lượt; phải xét hết phạm vi và các mốc quy định.
2. Không luôn luôn. Phải đọc phạm vi xét hết đã cam kết, ví dụ toàn đơn, tập góp ngưỡng hay tập hưởng của U gốc. Với chính sách mẫu theo tập hưởng, hàng chỉ góp ngưỡng nhưng ngoài tập hưởng không tự trở thành điều kiện chặn; hai tập phải được lưu rõ thay vì gọi chung là hàng áp dụng.
3. Kết quả lịch sử ghi U đã được xử lý đúng một lần. Mua mới còn chịu hạn, trạng thái chương trình, chủ thể, điều kiện giỏ, giới hạn, ngân sách và tồn hiện hành; khôi phục không tự giữ trước hoặc gia hạn các điều kiện đó.
4. Các hệ thống có thể tạo mã thông điệp khác nhau cho cùng tác động hoặc phát lại bằng chứng. Cần liên kết tới U gốc và quyền tối đa có thể khôi phục, đồng thời đối chiếu phần lượng/phiên bản để nhiều đầu vào không biến thành nhiều lượt.
5. Không. Nếu không có điều khoản giữ trước, quyền khôi phục chỉ cho phép được xét ưu đãi; việc chấp nhận lần mua mới vẫn phải tranh và giữ tồn hợp lệ. Khôi phục lượt không được lấy hàng đã cam kết cho đơn khác.
6. Cần giữ định danh nghĩa vụ, tham chiếu khoản hoàn, trạng thái bằng chứng và nguồn xác nhận. Gửi lệnh chưa chứng minh thành công, mất phản hồi cũng chưa chứng minh thất bại; phải tra cứu/đối soát cùng nghĩa vụ trước khi chốt quyền hoặc thử xử lý tiền tiếp theo.

</details>

## Checklist nghiệm thu

- [ ] Chốt đơn vị lượt và liên kết chương trình, chuỗi mã, quyền cấp, H/U gốc, khách nhận lại; không dùng riêng chuỗi mã làm định danh quyết định.
- [ ] Phân biệt mốc giữ, ghi dùng, giải phóng, khôi phục và cấp bù; chuyển H sang U không giảm khả dụng hai lần.
- [ ] Lưu riêng tập góp ngưỡng và tập hưởng của lần dùng, cùng phạm vi xét hết; kiểm ca tách đơn/kiện và hàng ngoài phạm vi còn giữ.
- [ ] Theo dõi phần lượng hủy/trả thực sự được chấp thuận; kiểm yêu cầu chồng lượng, trả bị từ chối và bản quyết định được sửa có thẩm quyền.
- [ ] Tính tiền hoàn từ phân bổ thực trả gốc theo từng phần lượng; đối soát lũy kế hoàn cộng tiền còn giữ bằng khoản đã thu khi không có điều chỉnh khác.
- [ ] Ghi riêng chính sách phí, thuế nếu có và quỹ tài trợ; không cộng mệnh giá mã vào tiền hoàn hoặc lấy tiền khách hoàn để tăng quỹ mã.
- [ ] Chốt mốc tiền có thẩm quyền; có nhánh chờ, thất bại và mất phản hồi theo cùng nghĩa vụ, không xem gửi lệnh là đã hoàn thành công.
- [ ] Chứng minh tổng tác động giải phóng/khôi phục không vượt quyền gốc khi sự kiện gửi lại, đến khác thứ tự hoặc nhiều nguồn đánh giá đồng thời.
- [ ] Kiểm trước/sau từng giới hạn bị U gốc chiếm; sự kiện U cũ không thay giữ hoặc dùng của lần mua lại mới.
- [ ] Kiểm khôi phục sau hạn hoặc khi chương trình khóa; thông báo phân biệt xử lý lượt và khả năng dùng, không tự gia hạn hoặc cấp quyền bù.
- [ ] Kiểm hai phiên mua lại, chiếc hàng cuối và ý định đặt hàng bị gửi lại; thất bại giữ nguyên giỏ không để lượt, quỹ hoặc tồn bị giữ treo ngoài chính sách.
- [ ] Bàn giao được người xử lý, bằng chứng đóng việc và nội dung khách được xem; không lộ dữ liệu của khách khác hoặc hứa kết quả còn đang chờ.

## Ghi nhớ

Tóm lại, một chính sách hoàn lượt tốt phải nối được **quyền gốc → phần lượng hậu mãi → nghĩa vụ tiền → kết quả khôi phục**, đồng thời giữ riêng khả năng dùng cho lần mua mới. Đừng cố làm bộ đếm đẹp bằng cách xóa lịch sử. Hãy làm cho từng lần giải phóng, từng lượt khôi phục và từng đồng hoàn đều giải thích được từ giao dịch đã thực sự xảy ra.

## Tài liệu tham khảo

Các nguồn dưới đây giúp đối chiếu cách nền tảng mô hình hóa lượt, giữ quyền và kết quả tiền; chúng không quy định chính sách hoàn lượt chung cho mọi cửa hàng. Các quy tắc CP-100/O1 và các bài thực hành là lựa chọn giả định đã nêu, không phải mô tả mặc định của Shopify, Voucherify hoặc Stripe.

1. [Voucherify — Rollback Redemption](https://docs.voucherify.io/api-reference/redemptions/rollback-redemption): Tra cứu việc đảo một lần sử dụng cụ thể, ghi lịch sử rollback và trả lượt về bộ đếm; dùng để phân biệt đảo quyền với hoàn tiền hàng, đồng thời kiểm giới hạn thao tác của nền tảng được chọn.
2. [Shopify Help Center — Discount codes FAQ](https://help.shopify.com/en/manual/discounts/discounts-faq): Đối chiếu giới hạn tổng/khách, mã đang bị giữ và thời hạn theo múi giờ; lưu ý hành vi giải phóng khi thanh toán bị từ chối của Shopify là hành vi nền tảng, không tự thay chính sách giữ xuyên các lần thử trong ca mẫu.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu hoàn toàn phần, hoàn từng phần, trạng thái chờ/thất bại và giới hạn tổng hoàn của một khoản thu; hỗ trợ tách yêu cầu hoàn khỏi kết quả tiền đã được xác nhận.
4. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra cứu gửi lại yêu cầu cùng khóa và phạm vi lưu kết quả của API; dùng để đối chiếu với yêu cầu chống lặp nghiệp vụ dài hạn theo U gốc, không thay bằng một mã thông điệp ngắn hạn.
