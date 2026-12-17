# Xử lý tạo vận đơn thành công ở đối tác nhưng phía gửi chưa nhận phản hồi

> **Trọng tâm bài học:** Khôi phục đúng mã vận đơn khi đối tác đã xử lý nhưng phía gửi bị timeout, đồng thời giữ nhất quán kiện hàng, nhãn, bảng kê bàn giao và nghĩa vụ COD. **Nguyên tắc cốt lõi:** Chưa nhận phản hồi là chưa rõ kết quả, không phải bằng chứng tạo thất bại; chỉ tiếp tục hoặc gửi lại khi có bằng chứng và điều kiện đã thỏa thuận với đối tác.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt ý định tạo vận đơn, lần truyền yêu cầu, vận đơn, kiện hàng và lần giao để xác định đúng phạm vi chống trùng.
- Lập bảng quyết định cho kết quả tra cứu: tìm thấy đúng mã, chưa tìm thấy, xác nhận không tạo và nhiều mã xung đột.
- Thiết kế hồ sơ đối soát và quy tắc tiếp nhận phản hồi đến muộn mà không nhân đôi vận đơn, bàn giao hoặc nghĩa vụ COD.
- Kiểm chứng trạng thái hàng bằng nhật ký quét mã, bảng kê bàn giao và bằng chứng giao hàng khi sự kiện lặp, đến sai thứ tự hoặc đồng bộ sau mất kết nối.
- Viết tiêu chí nghiệm thu cho giữ hàng, mở khóa tác nghiệp và xử lý lệch COD theo đúng phạm vi đợt gửi.

## 1. Tình huống nghiệp vụ: hết thời gian chờ không có nghĩa là tạo thất bại

Kho đã đóng gói xong và gửi yêu cầu tạo vận đơn sang đơn vị vận chuyển. Đối tác tiếp nhận, tạo mã vận đơn, nhưng phản hồi không quay về hệ thống gửi trước khi hết thời gian chờ. Nhân viên chỉ thấy thông báo lỗi kết nối hoặc màn hình vẫn đang xử lý.

Nếu xem đây là một lần tạo thất bại và lập tức tạo yêu cầu mới, hệ thống có thể làm phát sinh hai vận đơn cho cùng một nhu cầu gửi hàng. Hệ quả không chỉ nằm ở dữ liệu: kho có thể in hai bộ nhãn, xếp một kiện vào hai bảng kê, đặt hai lượt lấy hàng, hoặc ghi nhận trùng nghĩa vụ thu hộ. Ngược lại, nếu bỏ qua yêu cầu, hàng đã được đối tác cấp mã nhưng kho lại giữ hàng vì tưởng chưa tạo được.

Bài toán của BA logistics là đưa một kết quả **chưa rõ** về kết quả **có bằng chứng**, đồng thời giữ hàng hóa, chứng từ và trách nhiệm bàn giao nhất quán. Mục tiêu không phải làm cho màn hình hết báo lỗi bằng mọi cách.

> Quy tắc nền tảng: timeout chỉ chứng minh phía gửi chưa nhận được kết quả trong khoảng chờ. Nó không chứng minh đối tác chưa tạo vận đơn.

Phạm vi bài này là xử lý sự cố kết nối ngoài ý muốn với đối tác được phép sử dụng, cho luồng vận chuyển hàng hóa thông thường. Các lần gửi lại, tra cứu và xử lý ngoại lệ phải tuân theo hợp đồng tích hợp và quyền tác nghiệp đã thống nhất với đối tác.

## 2. Xác định đúng đối tượng trước khi đặt quy tắc chống trùng

| Đối tượng | Ý nghĩa trong nghiệp vụ | Cần lưu ý khi xử lý timeout |
|---|---|---|
| Đơn hàng | Nhu cầu mua bán, gồm hàng hóa và nghĩa vụ thanh toán | Một đơn có thể được tách gửi nhiều đợt; không dùng mã đơn làm khóa duy nhất trong mọi trường hợp |
| Kiện hàng | Đơn vị vật lý đã đóng gói, có mã kiện để quét và bàn giao | Kiện đang nằm ở đâu, mang nhãn nào và thuộc chuyến nào phải truy vết được |
| Vận đơn | Hồ sơ vận chuyển do đơn vị vận chuyển cấp, gắn với phạm vi hàng gửi cụ thể | Tạo vận đơn thành công không có nghĩa là đối tác đã nhận hàng |
| Lần giao | Một lần thực hiện giao tới người nhận | Một vận đơn có thể có nhiều lần giao; không tạo vận đơn mới chỉ để biểu diễn giao lại |
| Ý định tạo vận đơn | Một nhu cầu tạo vận đơn đã chốt đối tác, phạm vi kiện và phiên bản dữ liệu | Là đơn vị cần đối soát sau timeout; phải phân biệt với từng lần truyền yêu cầu |
| Lần truyền yêu cầu | Một lần hệ thống gửi thông điệp cho cùng ý định tạo | Gửi lại thông điệp không mặc nhiên là một nhu cầu vận chuyển mới |

Quan hệ giữa vận đơn và kiện phụ thuộc dịch vụ đã thỏa thuận. Có đối tác cấp một vận đơn cho một kiện; có dịch vụ quản lý nhiều kiện dưới một vận đơn. BA phải ghi rõ mô hình đang dùng, không suy từ cấu trúc của đơn hàng.

Ví dụ: đơn `DH-418` gồm ba kiện, nhưng chỉ hai kiện đủ điều kiện gửi trong đợt đầu. Khóa đối soát phải chỉ đúng hai kiện của đợt gửi này. Dùng duy nhất `DH-418` có thể khiến đợt gửi kiện thứ ba bị chặn nhầm là trùng. Ngược lại, mỗi lần nhân viên nhấn nút lại sinh một khóa hoàn toàn mới thì không còn bảo vệ được đợt gửi đầu tiên.

### Các bất biến cần bảo vệ

- Mỗi ý định tạo chỉ có một kết quả vận đơn chính thức được hệ thống công nhận. Nếu phát hiện nhiều mã đối tác, đó là ngoại lệ cần xử lý, không âm thầm chọn một mã rồi xóa dấu vết còn lại.
- Một kiện không đồng thời được xuất kho theo hai vận đơn đang có hiệu lực cho cùng chặng vận chuyển. Luồng đổi đối tác hoặc đổi vận đơn phải giải phóng liên kết cũ bằng quy trình được kiểm soát.
- Tạo vận đơn, in nhãn, đưa vào bảng kê, bàn giao vật lý, giao hàng và đối soát COD là các việc khác nhau. Thành công ở một việc không tự chứng minh các việc còn lại đã hoàn tất.
- Khoản phải thu COD phát sinh theo nghĩa vụ đã chốt, không phát sinh thêm chỉ vì hệ thống nhận lại cùng một kết quả tạo vận đơn.
- Dấu vết quét mã và chứng từ đã phát sinh phải được giữ lại khi sửa liên kết. Không xóa lịch sử để làm dữ liệu trông như chưa từng có sai lệch.

## 3. Phân biệt trạng thái yêu cầu với trạng thái vận chuyển

Để vận hành không nhầm lẫn, nên mô tả riêng ít nhất hai trục trạng thái.

**Trục kết quả tạo vận đơn** trả lời: đối tác đã tạo hồ sơ vận chuyển cho ý định này chưa?

| Trạng thái nghiệp vụ | Bằng chứng | Hành vi phù hợp |
|---|---|---|
| Chưa gửi | Chưa phát sinh lần gửi được ghi nhận | Cho phép gửi khi đủ dữ liệu và đúng quyền |
| Đang chờ kết quả | Đã ghi nhận ý định và bắt đầu gửi | Chặn thao tác tạo song song cho cùng ý định |
| Chưa rõ kết quả | Mất kết nối, timeout hoặc kết quả không đủ để kết luận | Tra cứu và đối soát; không trình bày là đã thất bại |
| Đã xác nhận tạo | Có mã vận đơn và đối chiếu đúng ý định, đối tác, tài khoản, phạm vi hàng | Liên kết mã chính thức, tiếp tục tác nghiệp được phép |
| Đã xác nhận không tạo | Có kết luận đủ tin cậy rằng lần xử lý không sinh vận đơn | Cho phép thử lại theo quy tắc của đối tác |
| Cần xử lý ngoại lệ | Thiếu khả năng tra cứu, dữ liệu không khớp hoặc có nhiều mã | Khóa hành động có rủi ro; giao người phụ trách xử lý |

**Trục vận chuyển** trả lời: hàng đang ở bước nào trong thực tế? Ví dụ: chờ in nhãn, chờ xuất kho, đã bàn giao, đang trung chuyển, đang giao, giao một phần, hoàn hàng. Các trạng thái này cần chứng cứ riêng như quét kiện, bảng kê có xác nhận hoặc bằng chứng giao hàng.

Một bản ghi có thể đồng thời là `đã xác nhận tạo` và `chưa bàn giao`. Nó cũng có thể rơi vào tình huống `cần xử lý ngoại lệ` trong khi hàng thực tế đã bàn giao bằng bảng kê dự phòng. Khi đó phải đối chiếu bảng kê và quét nhận hàng, không tự đưa hàng về trạng thái chưa xuất chỉ vì việc liên kết vận đơn bị chậm.

COD cần trục riêng: số phải thu, số đã thu có bằng chứng, số đối tác kê khai, số đã chuyển và phần chênh lệch. Không gộp các trục này thành một trạng thái “thành công”.

## 4. Dữ liệu tối thiểu để tìm lại đúng vận đơn

Đối soát sẽ khó thực hiện nếu trước khi gửi chỉ lưu mã đơn và một dòng lỗi. BA cần yêu cầu lưu một hồ sơ ý định tạo đủ để truy vết.

| Nhóm dữ liệu | Thành phần gợi ý | Mục đích vận hành |
|---|---|---|
| Định danh nội bộ | Mã ý định tạo, mã đợt gửi, phiên bản dữ liệu, danh sách mã kiện | Xác định chính xác nhu cầu nào đang được đối soát |
| Ngữ cảnh đối tác | Đơn vị vận chuyển, tài khoản hợp đồng, dịch vụ, chặng vận chuyển | Tránh nhận nhầm vận đơn thuộc tài khoản hoặc dịch vụ khác |
| Tham chiếu gửi sang | Mã tham chiếu người gửi mà đối tác lưu và hỗ trợ tra cứu | Tìm lại mã vận đơn khi mất phản hồi |
| Nội dung đã chốt | Phạm vi hàng, số kiện, địa chỉ, dịch vụ, số COD và đơn vị tiền | Phát hiện phản hồi không khớp; không tái gửi bằng dữ liệu đã bị thay đổi |
| Lịch sử lần truyền | Mã lần truyền, thời điểm gửi, kết quả kết nối, thời điểm hết chờ | Phân biệt cùng một ý định với nhiều lần truyền |
| Kết quả đối tác | Mã vận đơn, trạng thái xử lý, thời điểm đối tác ghi nhận, nguồn bằng chứng | Xác định mã chính thức và giải thích các kết quả đến muộn |
| Tác nghiệp vật lý | Nhãn đã in, kiện đã quét, bảng kê, chuyến xe, bên giữ hàng | Quyết định có thể tiếp tục, giữ lại hay cần kiểm kê |
| Trách nhiệm xử lý | Người/nhóm phụ trách, hạn xử lý, hành động và lý do | Không để hàng bị treo mà không có người nhận việc |

Cần phân biệt hai định danh thường bị gọi chung là “mã yêu cầu”:

1. **Mã ổn định của ý định tạo**: không đổi chỉ vì timeout hoặc nhân viên tải lại trang. Nếu đối tác có cơ chế xử lý lặp an toàn, mã này có thể là một phần của khóa đã thỏa thuận.
2. **Mã lần truyền**: thay đổi theo từng lần gửi để theo dõi kết nối, nhưng vẫn trỏ về ý định tạo ban đầu.

Chỉ thêm một mã vào yêu cầu không tạo ra bảo đảm chống trùng. Cần xác nhận đối tác lưu mã nào, phạm vi duy nhất là gì, thời gian lưu bao lâu và khi nhận lại cùng mã thì trả về kết quả cũ hay vẫn có thể tạo mới.

Bản ghi vận hành chỉ nên hiển thị thông tin cá nhân cần thiết. Nhật ký kỹ thuật phục vụ đối soát không được làm lộ thông tin xác thực hoặc sao chép tràn lan địa chỉ, số điện thoại người nhận cho các vai trò không cần dùng.

## 5. Luồng khôi phục sau timeout

```mermaid
flowchart TD
    A[Chốt ý định tạo và phạm vi kiện] --> B[Ghi nhận ý định trước khi gửi]
    B --> C[Gửi yêu cầu cho đối tác]
    C --> D{Có kết quả đủ tin cậy?}
    D -->|Có mã và khớp dữ liệu| E[Xác nhận mã vận đơn chính thức]
    D -->|Kết luận không tạo| F[Áp dụng quy tắc thử lại]
    D -->|Timeout hoặc mất kết nối| G[Chưa rõ kết quả]
    G --> H[Tra cứu theo tham chiếu đã thỏa thuận]
    H --> I{Kết quả đối soát}
    I -->|Tìm thấy đúng một mã khớp| E
    I -->|Chưa đủ kết luận| J[Chờ kiểm tra lại hoặc xử lý ngoại lệ]
    I -->|Xác nhận cuối cùng không tạo| F
    I -->|Nhiều mã hoặc không khớp| K[Giữ luồng rủi ro và giao xử lý]
    E --> L[Tiếp tục nhãn và bàn giao theo chứng cứ]
```

### Bước 1: ghi nhận ý định trước khi truyền

Phạm vi kiện, dịch vụ và COD phải được chốt thành một phiên bản có thể tìm lại. Nếu kết nối ngắt ngay sau khi đối tác tiếp nhận, hệ thống vẫn biết đang cần tra cứu điều gì.

Người dùng nhấn lại nút hoặc một tiến trình khác cùng chạy không được tạo ra hai ý định đang hoạt động cho cùng một phạm vi gửi ngoài quy tắc đã cho phép. Màn hình cần chỉ về hồ sơ đang xử lý thay vì chỉ báo lỗi chung.

### Bước 2: đưa về “chưa rõ kết quả” khi không có kết luận

Sau timeout, hiển thị ví dụ:

> Chưa xác nhận được kết quả tạo vận đơn. Hệ thống đang đối soát với đối tác. Không tạo lại hoặc thay nhãn cho các kiện thuộc đợt gửi này.

Thông báo nên kèm mã theo dõi nội bộ, trạng thái giữ hàng và người xử lý nếu đã quá hạn. Không hiển thị “Tạo thất bại, vui lòng tạo lại” nếu chưa có bằng chứng thất bại.

### Bước 3: tra cứu bằng định danh đã thống nhất

Ưu tiên khả năng tra cứu của đối tác theo tham chiếu người gửi hoặc khóa xử lý lặp. Kết quả tìm thấy phải được so với tài khoản hợp đồng, đợt gửi, số kiện và các dữ kiện quan trọng khác. Không nhận một mã chỉ vì trùng tên người nhận hoặc số điện thoại.

Nếu có một mã khớp, tiếp nhận mã đó vào ý định ban đầu. Đây là khôi phục liên kết của kết quả đã tồn tại, không phải tạo thêm vận đơn.

Nếu chưa tìm thấy, phân biệt:

- Đối tác chưa cập nhật dữ liệu tra cứu dù đã tiếp nhận yêu cầu.
- Yêu cầu vẫn đang được đối tác xử lý.
- Tra cứu bị lỗi, dùng sai tài khoản hoặc thiếu tham số.
- Đối tác có bằng chứng yêu cầu đã kết thúc mà không tạo vận đơn.

Chỉ trường hợp cuối mới có thể cung cấp kết luận “không tạo”, khi hợp đồng tích hợp xác định rõ ý nghĩa đó. Một kết quả “không tìm thấy” trên màn hình hoặc trong lần tra cứu đầu tiên chưa đủ để cho phép tạo lại.

### Bước 4: tiếp nhận phản hồi đến muộn một cách nhất quán

Phản hồi trực tiếp, thông báo chủ động từ đối tác và kết quả tra cứu có thể đến theo các thứ tự khác nhau. Chúng cần hội tụ về cùng một ý định tạo và mã vận đơn chính thức.

- Cùng mã, cùng ý định: bổ sung bằng chứng, không sinh bản ghi vận đơn và nghĩa vụ COD mới.
- Đã xác nhận tạo, sau đó nhận lỗi timeout của lần truyền cũ: lưu lỗi kết nối nhưng không hạ kết quả tạo xuống thất bại.
- Nhận mã khác với mã đã xác nhận: chuyển ngoại lệ, không tự ghi đè mã đang gắn với hàng đã in nhãn hoặc bàn giao.
- Thông báo thiếu tham chiếu hoặc không đối chiếu được: giữ riêng để xác minh; không tự ghép theo dữ liệu gần giống.

### Bước 5: giải phóng các bước vận hành đúng phạm vi

Sau khi xác nhận mã vận đơn, chỉ giải phóng những bước mà chứng cứ hiện có cho phép. Nếu nhãn chưa in, cho phép in nhãn đúng mã. Nếu đã in nhưng chưa quét ra kho, cần kiểm tra phiên bản nhãn đang dùng. Nếu hàng đã bàn giao theo cơ chế dự phòng được phê duyệt, cần đối chiếu chứng từ, không yêu cầu xuất hàng lần nữa.

## 6. Khi nào được gửi lại, khi nào phải dừng?

BA cần chốt bảng quyết định này với vận hành và đối tác. Không có một khoảng chờ cố định có thể thay thế bằng chứng.

| Tình huống đã xác minh | Quyết định nghiệp vụ | Điều kiện bắt buộc |
|---|---|---|
| Tra cứu thấy đúng một mã vận đơn phù hợp | Liên kết lại mã đã có | Đúng ý định, phạm vi kiện và tài khoản đối tác |
| Đối tác cho phép gửi lại cùng khóa và cam kết trả lại cùng kết quả | Có thể gửi lại để nhận kết quả của ý định cũ | Còn trong phạm vi bảo đảm, cùng nội dung đã chốt, không đổi khóa để né kết quả cũ |
| Đối tác xác nhận xử lý đã kết thúc và không sinh vận đơn | Có thể thử lại theo quy tắc được duyệt | Giữ liên hệ lịch sử, kiểm tra không có hành động vật lý hoặc kết quả xung đột |
| Tra cứu chưa thấy nhưng dữ liệu có độ trễ | Chờ kiểm tra tiếp | Có lịch kiểm tra và hạn chuyển người xử lý |
| Không có chức năng tra cứu hoặc không rõ ý nghĩa kết quả | Chuyển ngoại lệ | Người có quyền kiểm tra cổng đối tác hoặc xác minh theo kênh đã phê duyệt |
| Khóa xử lý lặp đã hết thời gian bảo đảm | Không giả định gửi lại vẫn an toàn | Đối soát theo tham chiếu và xử lý ngoại lệ trước quyết định mới |
| Có hai mã đối tác cho cùng ý định | Giữ các bước có nguy cơ tạo bàn giao trùng | Kiểm tra nhãn, quét, bảng kê, bên giữ hàng và điều kiện xử lý từng mã |
| Người dùng đổi địa chỉ, dịch vụ hoặc COD khi kết quả còn chưa rõ | Giữ yêu cầu thay đổi, chưa tạo ý định thay thế | Giải quyết kết quả cũ trước; xác định sửa, hủy hay tạo phiên bản mới theo quyền và hợp đồng |

Nếu phải xác minh qua người phụ trách đối tác, hồ sơ cần ghi câu hỏi cụ thể: tham chiếu này đã sinh mã nào, có yêu cầu nào còn đang xử lý, và kết luận nào cho phép tiếp tục. Không đóng vụ việc chỉ bằng ghi chú “đã gọi”.

Hủy một mã dư cũng không mặc nhiên an toàn. Cần biết mã đó đã được dùng để lấy hàng, có trong bảng kê hoặc đã phát sinh cước chưa. Nếu đã có dấu vết vật lý, việc hủy hoặc thay nhãn phải theo luồng điều chỉnh được phê duyệt. Không tự động hủy tất cả rồi tạo lại để làm sạch dữ liệu.

## 7. Kiểm soát tại kho, điểm trung chuyển và giao nhận

### 7.1. Giữ hàng có định danh, không làm hàng “biến mất”

Với đợt gửi còn chưa rõ kết quả, hệ thống cần cho biết các kiện đang bị giữ tại vị trí nào, thuộc ca làm việc nào và ai nhận trách nhiệm. Có thể tiếp tục công việc chuẩn bị không làm thay đổi cam kết vận chuyển nếu quy trình cho phép, nhưng không đưa các kiện vào bảng kê xuất với mã suy đoán.

Thời hạn chuyển ngoại lệ nên gắn với mốc đóng chuyến và thời gian bàn giao ca. Ngưỡng cụ thể phải được thống nhất theo điểm kho, đối tác và dịch vụ. Không để tác vụ đối soát tự lặp vô hạn trong khi chuyến xe sắp rời kho.

### 7.2. Nhãn và nhật ký quét mã

Nhật ký quét cần giữ mã kiện, mã vận đơn trên nhãn, thời điểm phát sinh tại thiết bị, thời điểm đồng bộ, địa điểm, loại thao tác và người/thiết bị thực hiện trong phạm vi cần thiết.

- In lại cùng một nhãn phải được nhận diện là in lại, không phải tạo vận đơn mới.
- Quét trùng cùng thao tác không làm tăng số kiện đã bàn giao hoặc số lần nhận hàng.
- Nếu một kiện xuất hiện với hai nhãn vận đơn, đưa vào ngoại lệ kiểm tra nhãn thực tế và bảng kê. Không tự dùng “mã có thời gian mới nhất”.
- Khi thiết bị mất kết nối, quét phát sinh trước có thể đồng bộ sau phản hồi tạo vận đơn. Cần xem cả thời điểm phát sinh và chứng từ bàn giao, không suy luồng vật lý chỉ từ thứ tự dữ liệu đến máy chủ.

### 7.3. Bảng kê và trách nhiệm bàn giao

Một vận đơn đã được đối tác cấp không đủ để kết luận đối tác đang giữ hàng. Bảng kê và xác nhận bàn giao cần thể hiện số kiện, mã kiện hoặc mức chi tiết đã thống nhất, bên giao, bên nhận và chênh lệch thực tế.

Khi đối soát tìm lại mã vận đơn sau timeout, việc đưa mã đó vào bảng kê không được tự tăng số kiện nếu bảng kê đã ghi nhận cùng kiện qua tham chiếu dự phòng. Cần một luồng bổ sung liên kết có lịch sử thay đổi, giữ nguyên chứng cứ ai đã giữ hàng tại mỗi thời điểm.

### 7.4. Giao một phần và nhiều lần giao

Phản hồi tạo vận đơn đến muộn chỉ giải quyết danh tính vận đơn. Nó không thay đổi số kiện đã giao hoặc tự đánh dấu hoàn tất một lần giao.

Nếu đã có bằng chứng giao một phần, phải giữ kết quả theo kiện hoặc theo dòng hàng ở mức được dịch vụ hỗ trợ. Kiện chưa giao vẫn phải có trạng thái tiếp theo rõ ràng: chờ giao lại, đang giữ tại điểm giao hoặc đang hoàn. Không dùng việc liên kết lại mã vận đơn để gộp các lần giao và xóa phần chưa hoàn tất.

Bằng chứng giao hàng cần được đối chiếu với vận đơn chính thức và đúng lần giao. Một thông báo tạo vận đơn lặp lại không được tạo thêm bằng chứng giao hoặc thay thế chứng từ người nhận đã xác nhận.

## 8. COD: khôi phục liên kết, không nhân đôi khoản phải thu

Trong lúc kết quả tạo chưa rõ, số COD đã gửi cần được giữ theo phiên bản của ý định tạo. Không tự lấy số COD hiện tại trên đơn hàng để kết luận dữ liệu đối tác đã nhận, vì đơn có thể được sửa sau thời điểm gửi.

Sau khi tìm lại vận đơn, đối chiếu ba lớp:

1. **Nghĩa vụ đã chốt:** số tiền cần thu theo đơn/đợt gửi và chính sách thu tiền đã duyệt.
2. **Bằng chứng thực hiện:** tiền thực thu trên bằng chứng giao hàng, biên nhận hoặc sự kiện thu hộ hợp lệ cho đúng lần giao.
3. **Bảng kê và chuyển tiền:** số đối tác kê khai, số thực chuyển, khoản khấu trừ theo thỏa thuận và phần còn chênh lệch.

Ví dụ vận đơn tìm lại có COD 600.000 đồng, còn đơn hàng đã được người dùng sửa thành 550.000 đồng sau timeout. Không âm thầm sửa một bên để hết lệch. Phải xác định yêu cầu thay đổi đã được đối tác chấp nhận hay chưa, hàng đã bàn giao hoặc giao tới khách chưa, và ai có quyền điều chỉnh. Đây là chênh lệch nội dung cần xử lý, không chỉ là lỗi hiển thị.

Với giao một phần, số COD được phép thu phụ thuộc chính sách đã xác định cho dịch vụ và đơn hàng. Không mặc định chia đều tiền theo số kiện. Hai lần nhận cùng một thông báo tạo vận đơn hoặc cùng một bảng kê cũng không được tạo hai khoản thu hay hai dòng đối soát độc lập cho cùng nghĩa vụ.

Nếu bảng kê COD dùng mã vận đơn chưa được liên kết nội bộ, đưa vào danh sách chưa khớp, đối soát theo tham chiếu và chứng từ. Không tạo một đơn hàng hoặc khoản phải thu mới chỉ để nhập được bảng kê.

## 9. Sản phẩm mẫu: khôi phục vận đơn và đóng hồ sơ sự cố

Các mã, thời điểm và số tiền dưới đây là dữ liệu giả định để học, không phải quy định chung của đối tác. Giả sử dịch vụ đang dùng hỗ trợ một vận đơn cho hai kiện, tra cứu bằng tham chiếu người gửi và có độ trễ cập nhật kết quả.

### Dữ kiện

- Đơn `DH-2601`, hai kiện `K-2601-A` và `K-2601-B`, cùng gửi trong đợt `DG-2601-01`.
- Ý định tạo `YT-2601-01`, phiên bản 1, đối tác `VC-A`, tài khoản hợp đồng `TK-KHO-01`, COD tổng 600.000 đồng.
- Quy trình của kho yêu cầu xác nhận được mã vận đơn trước khi in nhãn và đưa kiện vào bảng kê xuất.
- Đối tác ghi nhận tham chiếu của ý định tạo. Một lần tra cứu chưa thấy không phải kết luận cuối cùng rằng chưa tạo.

| Thời điểm giả định | Sự kiện | Dữ liệu phía gửi biết được |
|---|---|---|
| 09:00:00 | Ghi nhận ý định và gửi yêu cầu | Hai kiện thuộc cùng ý định đang chờ kết quả |
| 09:00:03 | Đối tác tạo `VD-85301` | Phía gửi chưa nhận phản hồi |
| 09:00:08 | Hết thời gian chờ ở phía gửi | Chuyển sang chưa rõ kết quả, không kết luận thất bại |
| 09:00:20 | Nhân viên nhấn lại thao tác tạo | Mở hồ sơ đang đối soát, không sinh ý định mới |
| 09:00:30 | Tra cứu lần đầu chưa thấy mã | Giữ trạng thái chưa rõ vì có độ trễ tra cứu |
| 09:02:20 | Tra cứu trả `VD-85301`, đúng tài khoản, hai kiện và COD | Xác nhận tạo, liên kết mã vào ý định ban đầu |
| 09:03:00 | Thông báo của đối tác đến muộn, vẫn là `VD-85301` | Lưu thêm bằng chứng, không tạo thêm vận đơn |
| 09:05:00 | In nhãn và quét hai kiện vào bảng kê | Ghi nhận chuẩn bị bàn giao, chưa tự coi là đã nhận hàng |
| 09:10:00 | Hai bên xác nhận bàn giao đủ hai kiện | Cập nhật bên chịu trách nhiệm giữ hàng theo chứng từ |

Trong nhánh xử lý bình thường của ví dụ, kết quả cuối là một ý định tạo, một mã vận đơn chính thức, hai kiện được bàn giao và nghĩa vụ COD ban đầu 600.000 đồng. Việc đã bàn giao không chứng minh đã giao thành công hoặc đã thu được tiền.

### Sản phẩm đầu ra: hồ sơ đóng sự cố và quy tắc tác nghiệp

Hồ sơ dưới đây đủ để ca kho sau đọc lại và biết điều gì đã được xác nhận, điều gì chưa được phép suy ra. Tên trường là mẫu nghiệp vụ, không phải đặc tả API của một hãng vận chuyển.

| Thành phần hồ sơ | Giá trị hoàn chỉnh trong nhánh bình thường |
|---|---|
| Phạm vi ý định | `YT-2601-01`, phiên bản 1; đơn `DH-2601`; đợt `DG-2601-01`; kiện `K-2601-A`, `K-2601-B` |
| Đối tác và tài khoản | `VC-A` / `TK-KHO-01`; tham chiếu gửi sang là `YT-2601-01` |
| Kết quả tạo | Đã xác nhận tạo `VD-85301`; nguồn xác nhận là kết quả tra cứu lúc 09:02:20 khớp phạm vi kiện, tài khoản và COD |
| Lịch sử sự cố | Timeout 09:00:08; nhấn lại chỉ mở hồ sơ cũ; tra cứu 09:00:30 chưa thấy; thông báo 09:03:00 bổ sung bằng chứng cùng mã |
| Nhãn và xuất kho | Nhãn cùng mã `VD-85301`; hai kiện phân biệt được ghi vào bảng kê; không có lần xuất thứ hai do thông báo đến muộn |
| Bàn giao và trách nhiệm | Bảng kê được hai bên xác nhận đủ hai kiện lúc 09:10:00; đối tác nhận trách nhiệm giữ hàng từ lần bàn giao này |
| COD | Nghĩa vụ đã chốt 600.000 đồng; chưa có bằng chứng thu tiền, chưa có bảng kê COD hoặc chứng từ chuyển tiền để xác nhận đã thu/đã chuyển |
| Quyết định đóng | Điều phối đối soát đóng riêng sự cố mất phản hồi sau khi xác nhận đúng mã và kho kiểm tra khớp nhãn, quét, bảng kê; vận chuyển và COD tiếp tục theo dõi ở hồ sơ tương ứng |

Các quy tắc nghiệm thu cho sản phẩm này:

| Mã | Given: điều kiện có trước | When: sự kiện | Then: kết quả phải đạt |
|---|---|---|---|
| SP-01 | Ý định phiên bản 1 đã lưu đủ hai kiện và 600.000 đồng | Yêu cầu hết thời gian chờ | Chuyển kết quả tạo sang chưa rõ; tạm chặn tạo song song, in nhãn và đưa vào bảng kê xuất theo quy trình kho của ca này |
| SP-02 | Ý định còn chưa rõ kết quả | Nhân viên nhấn lại hoặc tra cứu lần đầu chưa thấy | Giữ cùng ý định và phiên bản, không sinh tham chiếu mới; hiển thị hồ sơ đối soát và đầu mối xử lý |
| SP-03 | Tra cứu trả đúng `VD-85301`, tài khoản, hai kiện và 600.000 đồng | Điều phối xác nhận kết quả khớp | Gắn mã vào ý định cũ; cho phép in nhãn và chuẩn bị bảng kê, chưa ghi đối tác đã nhận hàng |
| SP-04 | Mã đã xác nhận và nghĩa vụ COD đã tồn tại | Thông báo cùng mã đến lúc 09:03:00 | Bổ sung bằng chứng vào lịch sử; số vận đơn chính thức vẫn là 1, số kiện vẫn là 2, nghĩa vụ COD vẫn là 600.000 đồng |
| SP-05 | Kho đã quét đủ hai kiện theo mã chính thức | Hai bên xác nhận bảng kê đủ hàng | Ghi nhận một lần bàn giao cho hai kiện; cập nhật bên giữ hàng, không tự ghi đã giao khách hoặc đã thu COD |

**Bốn điểm phân tích thiết kế:**

1. **Khóa theo ý định và phạm vi kiện, không theo nút bấm:** Nhấn lại tại 09:00:20 là yêu cầu xem/khôi phục kết quả cũ. Kiện gửi đợt khác vẫn có ý định riêng hợp lệ, không bị khóa nhầm vì trùng mã đơn.
2. **Bằng chứng có ý nghĩa hơn độ dài khoảng chờ:** Kết quả rỗng lúc 09:00:30 không kết thúc hồ sơ vì giả định đã nêu là tra cứu có độ trễ. Ngưỡng chuyển người xử lý là để bảo vệ mốc đóng chuyến, không phải tự tạo bằng chứng thất bại.
3. **Tách quyền mở nhãn khỏi xác nhận bàn giao:** Tìm lại mã lúc 09:02:20 chỉ mở bước kho được phép. Trách nhiệm giữ hàng chỉ chuyển khi có bảng kê xác nhận lúc 09:10:00.
4. **Đóng sự cố không đóng cả vòng đời vận đơn:** Khôi phục liên kết không tạo thêm khoản phải thu, không chứng minh đã giao hàng hoặc đã thu tiền. COD 600.000 đồng là nghĩa vụ đầu vào, không phải bằng chứng đã thu hoặc đã nhận chuyển tiền.

### Nhánh ngoại lệ của cùng sản phẩm

Nếu kết quả lúc 09:02:20 chỉ chứa `K-2601-A`, không chấp nhận nó làm bằng chứng đủ cho ý định hai kiện. Chuyển hồ sơ sang cần xử lý ngoại lệ, tiếp tục giữ nhãn/bảng kê xuất của cả đợt theo quy trình kho đã nêu; điều phối đối tác xác minh phạm vi vận đơn, còn kho xác nhận cả hai kiện vẫn ở vị trí giữ hàng. Không tự thêm kiện B vào mã đối tác và không tự tạo một mã mới cho B. Chỉ mở lại tác nghiệp khi có kết luận được phê duyệt về phạm vi đúng của từng kiện, đồng thời lưu lịch sử quyết định.

Nếu thay vì vậy đối tác trả thêm một mã khác sau khi hai kiện đã bàn giao theo `VD-85301`, giữ nguyên chứng cứ bàn giao đang có và mở ngoại lệ nhiều mã. Việc hủy mã dư phải xét mã đã dùng trên nhãn, bảng kê, tình trạng nhận hàng và quyền hủy; không tự hủy mã đang mang trách nhiệm vận chuyển.

## 10. Ngoại lệ cần thiết kế rõ trách nhiệm

| Ngoại lệ | Thao tác giữ an toàn vận hành | Bằng chứng cần bổ sung | Đầu mối xử lý phù hợp |
|---|---|---|---|
| Đối tác không hỗ trợ tra cứu theo tham chiếu | Giữ tạo mới cho cùng ý định | Kết quả kiểm tra trên cổng hoặc xác minh chính thức của đối tác | Điều phối tích hợp/đầu mối đối tác |
| Tìm thấy hai mã | Không in thêm nhãn, không xuất thêm theo mã thứ hai | Nhãn thực tế, bảng kê, quét nhận, tình trạng từng mã | Điều phối kho và đầu mối đối tác |
| Dữ liệu COD không khớp | Giữ hành động liên quan đến thu hộ hoặc thay đổi chưa rõ | Phiên bản đã gửi, chấp nhận thay đổi, chứng từ thu tiền | Vận hành và đối soát COD |
| Đã bàn giao nhưng chưa liên kết được mã | Không tạo thêm lần xuất | Bảng kê dự phòng được phép, số kiện và xác nhận nhận hàng | Kho giao, điểm nhận và điều phối |
| Người dùng muốn đổi đối tác | Chưa tạo vận đơn thay thế khi kết quả cũ còn treo | Kết luận về mã cũ, tình trạng hàng và điều kiện hủy | Điều phối vận tải theo quyền |
| Kết quả cũ quay về sau khi đã xử lý ngoại lệ | Không tự khôi phục hoặc hủy mã ngoài quyết định hiện hành | Lịch sử quyết định và phạm vi hàng từng mã | Người có quyền giải quyết ngoại lệ |

Trách nhiệm cụ thể cần được phân vai trong quy trình của doanh nghiệp. Hỗ trợ kỹ thuật có thể tìm lại thông điệp, nhưng không tự xác nhận hàng đang do ai giữ. Kho xác nhận vị trí vật lý, còn đối soát COD xác minh tiền theo chứng từ. Mỗi lần chuyển người xử lý cần có đầu việc, hạn xử lý và tiêu chí đóng vụ việc.

Trường hợp không thể hoàn tất trước giờ đóng chuyến cần một quyết định vận hành được phép: giữ lại chuyến sau, hoặc áp dụng quy trình dự phòng đã phê duyệt. Không tự tạo một đường vòng không có chứng từ chỉ để kịp xe.

## 11. Tiêu chí nghiệm thu tập trung vào vận hành logistics

Các tiêu chí sau có thể dùng để xây dựng kiểm thử với đối tác và nghiệm thu nội bộ. Tên trạng thái cụ thể có thể đổi, nhưng ý nghĩa và bằng chứng phải giữ rõ.

| Mã | Điều kiện và sự kiện | Kết quả cần quan sát |
|---|---|---|
| AC-01 | Đối tác đã tạo nhưng phản hồi bị mất | Phía gửi ghi chưa rõ kết quả, giữ đúng ý định và phạm vi kiện; không báo chắc chắn thất bại |
| AC-02 | Nhân viên nhấn lại khi đang đối soát | Không tạo ý định hoặc vận đơn mới; người dùng xem được hồ sơ đang xử lý |
| AC-03 | Tra cứu trả đúng một mã và khớp dữ liệu | Gắn mã vào ý định cũ, chỉ có một kết quả chính thức; mở đúng bước nhãn/bảng kê được phép |
| AC-04 | Tra cứu chưa tìm thấy nhưng đối tác chưa bảo đảm kết luận cuối | Không mở tạo mới chỉ vì kết quả rỗng; có lịch kiểm tra và người nhận ngoại lệ khi quá hạn |
| AC-05 | Đối tác xác nhận cuối cùng không tạo | Cho phép thử lại đúng quyền và cơ chế đã thỏa thuận, có liên kết lịch sử với sự cố ban đầu |
| AC-06 | Thông báo đến muộn trùng mã đã tìm thấy | Không tăng số vận đơn, số kiện, lần bàn giao hoặc số COD phải thu |
| AC-07 | Lỗi của lần truyền cũ đến sau xác nhận tạo | Không hạ kết quả tạo; vẫn lưu lỗi kết nối để truy vết |
| AC-08 | Hai nguồn trả hai mã khác nhau cho cùng ý định | Chuyển ngoại lệ, không tự ghi đè; giữ được cả hai mã và chứng cứ liên quan |
| AC-09 | Đổi COD hoặc địa chỉ khi chưa rõ kết quả | Tách yêu cầu thay đổi khỏi phiên bản đã gửi; không tạo thay thế hoặc sửa ngầm thông điệp cũ |
| AC-10 | Quét trùng một kiện sau khi khôi phục mã | Không tăng số kiện bàn giao; truy vết được các lần quét |
| AC-11 | Quét bàn giao khi ngoại tuyến rồi đồng bộ muộn | Thứ tự nhận dữ liệu không làm mất chứng từ hoặc tạo thêm lần xuất; có xử lý xung đột với bằng chứng vật lý |
| AC-12 | Đã có bằng chứng giao một phần trước khi dữ liệu liên kết được hoàn thiện | Giữ kết quả từng phần và từng lần giao; không tự hoàn tất phần còn lại |
| AC-13 | Bảng kê COD chứa mã vận đơn vừa tìm lại | Ghép vào đúng nghĩa vụ đã có; không nhân đôi khoản phải thu, khoản đã thu hoặc khoản chuyển tiền |
| AC-14 | Nhãn đã in cho mã khác với mã trả về | Không tự đổi nhãn hoặc hủy mã; tạo ngoại lệ kiểm tra kiện, bảng kê và tình trạng giữ hàng |
| AC-15 | Sự cố kéo dài qua ca kho hoặc sát giờ đóng chuyến | Hồ sơ có chủ sở hữu tiếp theo, vị trí kiện và quyết định giữ/gửi theo quy trình; không để hàng treo vô danh |

Khi thử nghiệm, cần kiểm tra cả màn hình vận hành, danh sách nhãn, bảng kê xuất, nhật ký quét và sổ đối soát COD. Chỉ thấy một dòng vận đơn trên màn hình chưa đủ để kết luận hệ thống không làm trùng nghĩa vụ hoặc chứng từ ở phía sau.

## 12. Hồ sơ BA cần chốt và cách theo dõi hiệu quả

Với chủ đề này, đầu ra quan trọng không phải một mô tả “có retry khi lỗi”, mà là các quyết định có thể nghiệm thu:

- Mô hình đơn, đợt gửi, kiện, vận đơn và lần giao của từng dịch vụ.
- Định danh ổn định, phạm vi chống trùng và cơ chế tìm lại kết quả với từng tài khoản đối tác.
- Ý nghĩa của “không tìm thấy”, độ trễ tra cứu dự kiến, thời hạn bảo đảm xử lý lặp và điều kiện kết luận không tạo.
- Bảng chuyển trạng thái riêng cho kết quả tạo, vận chuyển và COD, kèm nguồn bằng chứng được chấp nhận.
- Ma trận được phép/không được phép tại kho khi kết quả chưa rõ, gồm nhãn, bảng kê, bàn giao và đổi đối tác.
- Quyền giải quyết nhiều mã, sửa dữ liệu, hủy mã, tiếp tục hàng đã bàn giao và cách lưu dấu vết phê duyệt.
- Danh sách ngoại lệ có chủ sở hữu, thời hạn xử lý và tiêu chí đóng.

Có thể theo dõi số ý định chưa rõ kết quả còn mở, tuổi của hồ sơ treo, thời gian từ timeout đến xác nhận, số đợt gửi lỡ chuyến vì chưa đối soát xong, số trường hợp nhiều mã và số chênh lệch COD có liên quan. Cần đếm theo ý định tạo hoặc đợt gửi khi đo tác động vận hành, không đếm mỗi lần tra cứu như một sự cố mới. Ngưỡng cảnh báo do doanh nghiệp thống nhất dựa trên dịch vụ và mốc vận hành, không lấy tùy ý từ thời gian chờ kết nối.

Điểm mấu chốt là bảo toàn một chuỗi bằng chứng liên tục: **ý định gửi hàng → kết quả tạo vận đơn → nhãn và quét kiện → bảng kê bàn giao → bằng chứng giao hàng → đối soát COD**. Khi phản hồi bị mất, hệ thống cần khôi phục mắt xích bị thiếu, không tạo thêm một chuỗi cạnh tranh với chuỗi đã có.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Timeout thì hiển thị “tạo thất bại” và sinh tham chiếu mới khi bấm lại | Đồng nhất lỗi kết nối với kết quả nghiệp vụ; đối tác có thể đã tạo nên phát sinh hai mã, hai nhãn hoặc hai yêu cầu lấy hàng | Sai: timeout → tạo mới. Đúng: timeout → chưa rõ kết quả, mở hồ sơ ý định cũ và tra cứu theo tham chiếu đã thỏa thuận; chỉ gửi lại trong điều kiện đối tác bảo đảm |
| Dùng mã đơn làm khóa duy nhất, hoặc đổi khóa sau mỗi lần truyền | Mã đơn có thể chứa nhiều đợt gửi; khóa đổi liên tục lại mất khả năng nhận diện cùng nhu cầu. Một cách chặn nhầm kiện gửi sau, cách kia để lọt vận đơn trùng | Gắn khóa ổn định với ý định, phạm vi kiện và phiên bản đã chốt; lưu mã lần truyền riêng. Ví dụ đợt hai của cùng đơn có ý định khác, còn truyền lại đợt một vẫn trỏ ý định cũ |
| Thấy tra cứu rỗng lần đầu là cho đổi đối tác ngay | Không tính đến độ trễ, phạm vi tài khoản hoặc yêu cầu đang xử lý; mã cũ có thể xuất hiện khi kiện đã mang nhãn đối tác mới | Xác minh ý nghĩa “không tìm thấy”, kiểm tra đúng tài khoản và lịch sử; đặt hạn chuyển điều phối. Chỉ thay thế sau khi kết quả cũ và trạng thái hàng được giải quyết theo quyền |
| Phản hồi mới đến thì ghi đè mọi trạng thái cũ | Lấy thứ tự nhận dữ liệu làm thứ tự nghiệp vụ; timeout cũ có thể xóa xác nhận tạo hoặc mã khác ghi đè nhãn đã dùng | Lưu nguồn và thời điểm từng bằng chứng; cùng mã chỉ bổ sung, lỗi truyền cũ không hạ xác nhận. Mã xung đột đi ngoại lệ có kiểm tra nhãn/bảng kê, không chọn tự động theo thời gian mới nhất |
| Tìm được mã thì tự ghi đã bàn giao và đếm mỗi lần quét là một kiện | Gộp hồ sơ vận đơn với hàng vật lý; quét lặp hoặc đồng bộ muộn làm tăng số kiện, chuyển trách nhiệm khi bên nhận chưa xác nhận | Chỉ đếm kiện phân biệt trong đúng thao tác/bảng kê; giữ các lần quét làm lịch sử. Xác nhận bàn giao dựa trên chứng từ hai bên, không dựa riêng vào việc có mã vận đơn |
| Nhập thông báo vận đơn hoặc bảng kê COD lần nữa là thêm khoản phải thu; giao một kiện thì coi đã thu hết | Không có liên kết nghĩa vụ và chứng từ duy nhất, hoặc suy tiền từ trạng thái giao; sổ thu hộ bị nhân đôi, sai khoản còn phải thu | Ghép về nghĩa vụ đã chốt và đúng lần giao; tiếp nhận lại cùng chứng từ không tăng tiền. Giao một phần phải áp chính sách thu tiền đã duyệt và bằng chứng thực thu; giữ chênh lệch để đối soát thay vì sửa số cho khớp |

## Bài thực hành

Các bài dưới đây độc lập, dùng dữ liệu giả định và chỉ xử lý sự cố kết nối ngoài ý muốn trong tích hợp được ủy quyền. Số tiền đều là VND; không suy cơ chế của một đối tác trong bài này thành cam kết chung của các hãng vận chuyển.

### Bài 1. Chọn bằng chứng đủ để liên kết mã

Ý định `YT-410`, phiên bản 1, thuộc tài khoản `TK-BAC`, đối tác `VC-B`, tham chiếu `YT-410`, gồm hai kiện `K-410-A`, `K-410-B`, COD 420.000 đồng. Yêu cầu đã timeout; hàng vẫn ở kho, chưa in nhãn. Quy trình chỉ cho in nhãn sau khi xác nhận được mã khớp. Tra cứu có đủ danh sách mã kiện, tham chiếu, đối tác, tài khoản và COD, trả các bản ghi sau:

| Mã vận đơn | Tham chiếu | Tài khoản | Phạm vi kiện | COD |
|---|---|---|---|---:|
| `VD-410-X` | `YT-410` | `TK-NAM` | `K-410-A`, `K-410-B` | 420.000 |
| `VD-410-Y` | `YT-411` | `TK-BAC` | `K-411-A` | 420.000 |
| `VD-410-Z` | `YT-410` | `TK-BAC` | `K-410-A`, `K-410-B` | 420.000 |

Cả ba bản ghi đều ghi đối tác `VC-B`. Giả định kết quả tra cứu đầy đủ trong phạm vi tài khoản này, không có mã xung đột khác và dữ liệu dịch vụ đã khớp.

**Yêu cầu đầu ra:** Lập bảng đạt/không đạt từng ứng viên, nêu mã được xác nhận và quyết định bước kho nào có thể mở. Viết hai điều kiện kiểm tra trước khi mở tác nghiệp, bao gồm dữ liệu đối tác và tình trạng kiện; không ghép các ứng viên thành một vận đơn.

### Bài 2. Giữ kết quả khi phản hồi đến sai thứ tự

Ý định `YT-520`, phiên bản 1, tài khoản `TK-TRUNG`, một kiện `K-520`, COD 0 đồng, đã được ghi trước khi gửi. Nội dung không đổi trong toàn bộ bài. Hợp đồng cho phép tra cứu theo tham chiếu nhưng có độ trễ; chưa có cam kết cho gửi lại yêu cầu tạo một cách an toàn. Nhật ký phía gửi theo thứ tự nhận:

| Bước | Sự kiện quan sát được |
|---|---|
| 1 | Yêu cầu tạo timeout; chưa biết đối tác có tạo hay không |
| 2 | Tra cứu trả chưa tìm thấy; chưa phải kết luận cuối cùng |
| 3 | Nhân viên nhấn nút tạo lần nữa |
| 4 | Thông báo hợp lệ của đối tác trả `VD-520`, đúng tham chiếu, tài khoản, kiện và COD |
| 5 | Bản thông báo cùng mã và cùng ý định được nhận lại |
| 6 | Bản ghi lỗi timeout của lần truyền tại bước 1 được đồng bộ muộn |

**Yêu cầu đầu ra:** Viết kết quả tạo và hành động kho được phép sau từng bước. Cho biết số ý định, số vận đơn chính thức và nghĩa vụ COD cuối cùng. Nêu dữ liệu nào cần lưu để giải thích vì sao bước 6 không đảo kết quả bước 4. Quy trình kho chỉ cho chuẩn bị nhãn/bảng kê sau xác nhận mã; chưa có chứng từ bàn giao trong bài.

### Bài 3. Đối soát quét ngoại tuyến và bảng kê dự phòng

Đợt gửi `DG-630` gồm hai kiện `K-630-A`, `K-630-B`, ý định `YT-630`. Do timeout, mã vận đơn chưa liên kết lúc xe đến. Riêng ca này có quy trình dự phòng đã phê duyệt cho phép bàn giao bằng tham chiếu `YT-630`, có bảng kê ký hai bên và liên kết mã sau; đây không phải quyền mặc định cho mọi kho.

| Bằng chứng | Thời điểm phát sinh | Thời điểm hệ thống nhận | Nội dung |
|---|---|---|---|
| Quét `S-631` | 08:58 | 09:12 | Kiện A được xếp vào bảng kê `BK-630`, thiết bị đang ngoại tuyến |
| Quét `S-632` | 08:59 | 09:12 | Kiện B được xếp vào `BK-630`, cùng điểm giao |
| Bảng kê `BK-630` | 09:00 | 09:01 | Hai bên xác nhận đủ A, B; bên nhận là `VC-C` |
| Kết quả tra cứu | 09:05 | 09:05 | `VD-630` khớp `YT-630`, tài khoản và cả hai kiện |
| Bản truyền lại `S-631` | 08:58 | 09:13 | Cùng mã sự kiện, cùng kiện, cùng thao tác với dòng đầu |

**Yêu cầu đầu ra:** Lập kết quả đối soát cuối cùng: số kiện phân biệt, số lần bàn giao, bên giữ hàng và thời điểm có chứng cứ chuyển trách nhiệm. Nêu cách bổ sung `VD-630` vào bảng kê dự phòng mà không tạo lần xuất mới. Viết ba tiêu chí nghiệm thu cho đồng bộ muộn, quét trùng và thiếu một kiện trên kết quả tra cứu; nhánh thiếu kiện là ca kiểm thử riêng, không thay đổi dữ kiện nhánh chính.

### Bài 4. Thiết kế xử lý giao một phần và lệch COD

Sau timeout, `YT-740` đã được khôi phục đúng về `VD-740`. Vận đơn có hai kiện `K-740-A`, `K-740-B`, nghĩa vụ COD đã chốt 900.000 đồng. Chính sách được phê duyệt cho ca này quy định A thu 600.000 đồng, B thu 300.000 đồng và chỉ thu phần được giao thành công. Đây là phân bổ theo dữ liệu nghiệp vụ, không phải chia đều theo số kiện.

- Lần giao `LG-741`: bằng chứng giao hàng xác nhận chỉ giao A và đã thu 600.000 đồng. B chưa giao, đang giữ tại điểm giao để giao lại.
- Bảng kê COD `COD-741`, dòng `D-01`, ghi đối tác đã thu 900.000 đồng cho `VD-740`. Dòng này được nhập lại nguyên vẹn một lần do gián đoạn kết nối.
- Chứng từ chuyển tiền `CT-741` ghi đã chuyển 600.000 đồng cho nghĩa vụ này. Giả định không có phí khấu trừ, chưa có bằng chứng điều chỉnh hoặc hoàn tiền.
- Một thông báo tạo vận đơn cùng `VD-740` đến muộn sau các chứng từ trên.

**Yêu cầu đầu ra:** Lập bảng sáu số: nghĩa vụ gốc, mức được phép thu ở lần giao này, thực thu có bằng chứng, đối tác kê khai, thực chuyển, chênh lệch kê khai so với thực thu. Nêu phần COD của B cần theo dõi tiếp, tránh cộng trùng cùng một chênh lệch. Viết bảng quyết định tối thiểu ba dòng cho nhập lại dòng COD, thông báo tạo đến muộn và chênh lệch tiền; kèm ba tiêu chí Given–When–Then về giao một phần, chống ghi trùng và điều kiện đóng chênh lệch.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** `VD-410-X` không đạt vì sai tài khoản hợp đồng; `VD-410-Y` không đạt vì khác tham chiếu và phạm vi kiện; `VD-410-Z` khớp các trường yêu cầu. Theo giả định kết quả đầy đủ và không có xung đột, xác nhận Z cho ý định cũ, mở in nhãn và chuẩn bị bảng kê theo quy trình. Không tự đánh dấu đã bàn giao, vì có mã không phải bằng chứng bên nhận đã nhận hàng.

Hai điều kiện kiểm tra: (1) Nguồn kết quả hợp lệ; Z khớp đối tác, tài khoản, tham chiếu, dịch vụ, cả hai kiện và COD 420.000 đồng của phiên bản 1, không còn mã xung đột cho ý định. (2) Kho kiểm chứng hai kiện vẫn ở kho, chưa dùng nhãn/bảng kê theo mã khác và người thao tác có quyền in nhãn. X không được nhận nhầm vì chỉ trùng tham chiếu; Y không được nhận nhầm vì chỉ cùng tài khoản và số tiền. Nếu phát hiện thêm mã cùng ý định nhưng thiếu kiện thì điều kiện không xung đột không còn đạt, cần ngoại lệ thay vì mở kho tự động.

**Bài 2.** Sau bước 1 và 2, kết quả là chưa rõ, tạm chặn tạo song song và bước nhãn/bảng kê. Bước 3 chỉ mở hồ sơ `YT-520` đang đối soát, không tạo ý định hay lần gửi tạo mới do chưa có bảo đảm gửi lại an toàn. Bước 4 xác nhận tạo `VD-520`, cho chuẩn bị nhãn/bảng kê theo quy trình nhưng chưa ghi đã bàn giao. Bước 5 giữ nguyên kết quả và quyền tác nghiệp, bổ sung lịch sử nhận lặp. Bước 6 vẫn đã xác nhận tạo; lỗi thuộc lần truyền cũ, không chứng minh vận đơn đã biến mất.

Cuối bài có 1 ý định, 1 vận đơn chính thức và nghĩa vụ COD bằng 0 đồng; không có chứng cứ chuyển trách nhiệm giữ hàng. Cần lưu mã ý định, phiên bản và nội dung đã chốt, mã lần truyền, tham chiếu đối tác, nguồn phản hồi, mã vận đơn, thời điểm phát sinh và thời điểm nhận. Nhờ liên kết đó, hệ thống phân biệt lỗi kết nối cũ với kết quả nghiệp vụ có bằng chứng.

**Bài 3.** Kết quả là 2 kiện phân biệt, 1 lần bàn giao, bên giữ hàng là `VC-C` theo bảng kê xác nhận lúc 09:00. Có ba bản ghi truyền quét nhưng chỉ hai sự kiện phân biệt `S-631`, `S-632`; bản truyền lại không phải kiện thứ ba. Tra cứu lúc 09:05 bổ sung `VD-630` vào liên kết giữa `YT-630`, hai kiện và `BK-630`, ghi thời điểm/người hoặc quy tắc cập nhật, giữ nguyên tham chiếu dự phòng và chứng từ ký; không sinh bảng kê xuất mới.

Ba tiêu chí gợi ý: (1) Given bảng kê dự phòng được phê duyệt và đã ký đủ hai kiện, When quét ngoại tuyến đến sau kết quả tra cứu, Then giữ một lần bàn giao lúc 09:00 và liên kết các quét vào bảng kê cũ, không đổi thời điểm giao thành 09:12. (2) Given đã có `S-631`, When nhận cùng mã và nội dung, Then lưu dấu vết truyền lặp nhưng số kiện vẫn là 2. (3) Given ca kiểm thử riêng có tra cứu chỉ trả A, When so phạm vi hai kiện, Then mở ngoại lệ chênh phạm vi, không xác nhận vận đơn đầy đủ hoặc tự tạo vận đơn B; giữ chứng từ bên nhận đã ký để xác minh trách nhiệm. Bằng chứng vật lý không bị xóa chỉ vì kết quả tích hợp thiếu kiện.

**Bài 4.** Bảng số cần có:

| Chỉ tiêu | Số tiền VND | Ý nghĩa |
|---|---:|---|
| Nghĩa vụ gốc | 900.000 | Tổng đã chốt cho hai kiện |
| Được phép thu ở `LG-741` | 600.000 | Chỉ A giao thành công theo chính sách ca này |
| Thực thu có bằng chứng | 600.000 | Theo bằng chứng của `LG-741` |
| Đối tác kê khai | 900.000 | Chỉ tính dòng `D-01` một lần |
| Thực chuyển | 600.000 | Theo `CT-741`, không có phí trong giả định |
| Kê khai trừ thực thu | +300.000 | Chênh lệch cần xác minh, không tự tạo khoản thu thêm |

COD 300.000 đồng của B thuộc nghĩa vụ chưa hoàn tất, theo dõi theo lần giao lại hoặc quyết định xử lý tiếp theo; chưa coi là đã thu. Kê khai trừ thực chuyển cũng là 300.000 đồng, còn thực thu trừ thực chuyển là 0 đồng. Hai phép đối chiếu đầu chỉ ra cùng mức lệch kê khai trong dữ kiện này, không cộng thành khoản thiếu 600.000 đồng.

| Điều kiện/sự kiện | Quyết định | Bằng chứng và người xử lý |
|---|---|---|
| Nhập lại nguyên dòng `COD-741/D-01` | Nhận diện cùng chứng từ và dòng, không tăng số kê khai | Giữ lịch sử nhập; nếu nội dung dòng đổi thì chuyển kiểm tra phiên bản thay vì bỏ qua |
| Thông báo tạo `VD-740` đến muộn | Bổ sung vào `YT-740`, không thay kết quả giao A/B và không tăng nghĩa vụ | Đối chiếu tham chiếu, tài khoản, phạm vi và phiên bản đã xác nhận |
| Kê khai 900.000 nhưng thực thu và chuyển 600.000 | Mở chênh lệch 300.000 cho đối soát COD, không tự sửa bằng chứng hoặc đánh dấu đã thu đủ | Đối soát COD xác minh với bảng kê, bằng chứng giao và chứng từ chuyển theo quyền |

Ba tiêu chí: (1) Given chính sách A/B và bằng chứng `LG-741`, When nhận kết quả giao một phần, Then A đã giao/thu 600.000, B chờ giao lại/chưa có bằng chứng thu 300.000; không hoàn tất toàn vận đơn. (2) Given dòng `COD-741/D-01` đã ghi, When nhận lại nguyên vẹn, Then tổng kê khai vẫn 900.000 và chỉ một nghĩa vụ gốc 900.000, có lịch sử lần nhận lại. (3) Given chênh lệch kê khai 300.000 đang mở, When người có quyền ghi nhận chứng từ điều chỉnh được chấp thuận hoặc bằng chứng hợp lệ làm rõ khoản lệch, Then đối chiếu lại đủ các lớp tiền và chỉ đóng khi hết chênh lệch chưa giải thích, lưu lý do và phê duyệt. Trong dữ kiện hiện có chưa đủ điều kiện đóng.

</details>

## Câu hỏi tự kiểm tra

Các câu 1–6 sử dụng sản phẩm mẫu ở mục 9; câu 7 kiểm tra cách phân biệt trạng thái.

1. Tại 09:00:08, có được cho phép một yêu cầu mới với tham chiếu mới không? Vì sao?
2. Tại 09:00:30, cần thêm bằng chứng gì để kết luận không tạo?
3. Thông báo đến lúc 09:03:00 có làm phát sinh một vận đơn hoặc nghĩa vụ COD mới không?
4. Nếu tại 09:02:20 kết quả trả về chỉ có một kiện, hệ thống có được mở khóa xuất cả hai kiện không?
5. Nếu một kiện được quét trùng khi xếp hàng, số kiện trong bảng kê phải là bao nhiêu?
6. Giả sử lần giao đầu sau đó chỉ giao kiện A, có được ghi nhận ngay toàn bộ 600.000 đồng đã thu không?
7. Vì sao “đã xác nhận tạo”, “đã bàn giao” và “đã chuyển COD” không nên là các tên khác nhau của cùng một trạng thái thành công?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Không. Ý định cũ chưa có kết luận; tham chiếu mới có thể tạo một nhu cầu khác ở đối tác. Cần tiếp tục đối soát theo ý định cũ hoặc dùng cách nhận lại kết quả mà đối tác đã bảo đảm an toàn.
2. Cần kết luận của nguồn có thẩm quyền rằng lần xử lý đã kết thúc và không sinh vận đơn, theo ý nghĩa và phạm vi tra cứu đã thỏa thuận. Chỉ chờ lâu hơn không tự tạo ra bằng chứng này.
3. Không. Đây là cùng mã, cùng ý định. Nó bổ sung lịch sử xác nhận, không tăng tổng số vận đơn, số kiện hay COD phải thu.
4. Không. Kết quả không khớp phạm vi đã chốt. Giữ các bước có rủi ro và kiểm tra sự khác biệt, không tự bổ sung kiện vào hồ sơ đối tác.
5. Hai kiện phân biệt. Lưu được dấu vết quét trùng nhưng không đếm thành ba kiện bàn giao; thao tác lặp không làm phát sinh thêm hàng vật lý.
6. Không suy từ số kiện đã giao. Cần chính sách thu COD cho giao một phần và bằng chứng tiền thực thu của lần giao đó. Tổng nghĩa vụ ban đầu không phải bằng chứng đã thu đủ tiền.
7. Ba mốc thuộc ba trục bằng chứng khác nhau: mã vận đơn chứng minh có hồ sơ vận chuyển, bảng kê xác nhận chứng minh bàn giao vật lý, chứng từ chuyển tiền chứng minh dòng tiền. Gộp lại sẽ làm có mã đồng nghĩa đã xuất hàng hoặc đã nhận tiền, che giấu kiện chưa giao và khoản tiền chưa đối soát.

</details>

## Checklist nghiệm thu

- [ ] Mỗi ý định có phạm vi kiện, đợt gửi, đối tác, tài khoản, phiên bản dữ liệu và tham chiếu tra cứu đã chốt trước lần gửi đầu.
- [ ] Mã lần truyền được tách khỏi mã ý định; bấm lại khi chưa rõ kết quả không tạo ý định song song cho cùng phạm vi.
- [ ] Timeout và kết quả tra cứu chưa có kết luận không bị hiển thị thành thất bại chắc chắn hoặc tự mở tạo mới.
- [ ] Điều kiện gửi lại, phạm vi/thời hạn bảo đảm xử lý lặp và ý nghĩa “không tìm thấy” có xác nhận trong hợp đồng tích hợp; không dùng khoảng chờ tùy ý để thay thế.
- [ ] Kết quả tìm lại được kiểm tra đủ tài khoản, tham chiếu, phạm vi kiện, dịch vụ và nội dung COD đã chốt; nhiều mã hoặc thiếu kiện đều có nhánh ngoại lệ.
- [ ] Phản hồi trùng chỉ bổ sung lịch sử; lỗi truyền cũ không hạ xác nhận tạo; mã xung đột không tự ghi đè mã đã in nhãn/bàn giao.
- [ ] Quyền in nhãn, lập bảng kê và xác nhận bàn giao được mở riêng theo bằng chứng; khôi phục mã không tự tạo lần xuất hay chuyển bên giữ hàng.
- [ ] Quét ngoại tuyến lưu được thời điểm phát sinh và đồng bộ; quét trùng không tăng số kiện; bảng kê dự phòng chỉ được dùng trong quy trình đã phê duyệt.
- [ ] Giao một phần giữ kết quả từng kiện và lần giao; số COD được phép thu dựa trên chính sách đã duyệt, không mặc định chia đều hay thu đủ.
- [ ] Nhập lại bảng kê COD không nhân đôi nghĩa vụ hoặc dòng tiền; kê khai, thực thu, thực chuyển và chênh lệch đối chiếu được bằng chứng từ.
- [ ] Hồ sơ treo có vị trí kiện, chủ sở hữu, hạn xử lý theo mốc đóng chuyến/bàn giao ca và tiêu chí đóng; ngoại lệ nhiều mã có kiểm tra tình trạng nhãn, hàng và quyền hủy.
- [ ] Nhật ký đối soát đủ truy vết nhưng không chứa thông tin xác thực; dữ liệu người nhận chỉ hiển thị cho vai trò cần dùng trong tác nghiệp.

## Tài liệu tham khảo

- [RFC 9110: HTTP Semantics — RFC Editor](https://www.rfc-editor.org/rfc/rfc9110). Tra cứu mục 9.2.2 về phương thức có tính lặp an toàn và mục 9.3.3 về POST; dùng để phân biệt ngữ nghĩa truyền thông với bảo đảm chống trùng nghiệp vụ trong hợp đồng tạo vận đơn.
- [AWS Builders' Library](https://aws.amazon.com/builders-library/). Tìm bài “Making retries safe with idempotent APIs” để đối chiếu cách nhận diện cùng ý định, xử lý kết quả đến muộn và phạm vi cam kết khi gửi lại; chỉ áp dụng sau khi xác nhận khả năng thực tế của đối tác logistics.
- [GS1 — EPCIS](https://www.gs1.org/standards/epcis). Tra cứu chuẩn chia sẻ sự kiện truy xuất hàng hóa để xây dựng yêu cầu về định danh kiện, thời điểm, địa điểm và ngữ cảnh sự kiện; dùng hỗ trợ đối soát quét/bàn giao, không coi chuẩn này là cam kết API tạo vận đơn của hãng vận chuyển.
