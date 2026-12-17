# Phân biệt một lần liên hệ thất bại với một lần giao đã thực hiện

> **Trọng tâm bài học:** Tách sự kiện liên hệ khỏi lần giao thực tế để đếm đúng theo kiện và chọn đúng bước xử lý tiếp theo. **Nguyên tắc cốt lõi:** Chỉ công nhận lần giao khi có đủ điều kiện nghiệp vụ và bằng chứng được phép; cuộc gọi, lần quét hoặc thông điệp gửi lại không tự tạo thêm lần giao.

## Mục tiêu học tập

- Phân loại đúng liên hệ thất bại, hẹn lại từ xa và lần giao tại điểm được phép trong nhật ký vận hành.
- Xác định đơn vị đếm giữa đơn hàng, vận đơn, kiện và lượt ghé giao; tính số lần giao hợp lệ theo từng kiện.
- Thiết kế điều kiện công nhận, chờ xác minh và điều chỉnh lần giao dựa trên chuỗi bàn giao cùng bằng chứng tối thiểu.
- Kiểm chứng bộ đếm và trạng thái khi quét trùng, mất kết nối hoặc nhận dữ liệu sai thứ tự.
- Đối chiếu kết quả giao một phần với POD, trách nhiệm giữ kiện và bảng kê COD để viết tiêu chí nghiệm thu.

Trong vận hành giao nhận, “không gọi được cho người nhận” và “đã đến giao nhưng không giao được” là hai sự kiện khác nhau. Nếu hệ thống coi chúng là một, đơn vị vận chuyển có thể tăng sai số lần giao, dừng giao sớm, tính sai hiệu suất và đưa hàng vào luồng hoàn khi hàng chưa từng được đưa đến điểm giao.

Ngược lại, một nhân viên có thể đã đến đúng điểm giao, thực hiện bước giao theo quy trình nhưng người nhận vắng mặt. Việc chưa kết nối được điện thoại không làm mất đi sự kiện giao thực tế đó. Bài toán phân tích nghiệp vụ không phải chọn một nhãn dễ dùng, mà là xác định **sự kiện nào đã xảy ra, ở cấp đối tượng nào, bằng chứng nào đủ dùng và hệ quả vận hành nào được phép phát sinh**.

Bài học dùng hàng hóa thông thường và dữ liệu giả lập. Các quy tắc kiểm đếm bên dưới là thiết kế minh họa để phân tích; doanh nghiệp phải xác nhận chính sách thực tế của mình, không coi đây là một chuẩn bắt buộc cho mọi hãng vận chuyển.

## 1. Tách rõ các đối tượng trước khi nói đến “lần giao”

| Đối tượng | Ý nghĩa trong bài học | Điều không nên suy ra |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại của người mua và người bán | Một đơn luôn chỉ có một kiện hoặc một kết quả giao |
| Kiện hàng | Đơn vị vật lý được đóng gói, quét mã, bàn giao và giao nhận | Một kiện đã giao thì mọi kiện cùng đơn đều đã giao |
| Vận đơn | Hồ sơ vận chuyển có mã tra cứu, liên kết một hay nhiều kiện theo mô hình của doanh nghiệp | Mỗi cập nhật vận đơn tương ứng một lần đến giao |
| Nhiệm vụ giao | Phần việc được giao cho nhân viên hoặc tuyến, có các kiện dự kiến giao | Có nhiệm vụ trên ứng dụng nghĩa là đã thực hiện giao |
| Lần liên hệ | Một hoạt động gọi điện, nhắn tin hoặc kênh liên lạc được phép, có thời điểm và kết quả | Liên hệ thất bại nghĩa là người nhận đã từ chối nhận hàng |
| Lần giao | Một lượt thực hiện nghiệp vụ giao tại điểm được phép theo tiêu chí đã xác nhận | Mỗi cuộc gọi hoặc mỗi lần quét mã tạo thêm một lần giao |
| Kết quả theo kiện trong lần giao | Kết quả của từng kiện tham gia cùng lượt giao | Tất cả kiện trong cùng một lượt có chung kết quả |

Một đơn hàng có thể được tách thành hai kiện. Hai kiện có thể cùng đi một vận đơn, nhưng chỉ một kiện được mang đến giao. Một lượt đến địa chỉ có thể tạo một `attempt_id` dùng chung cho chuyến ghé đó, đồng thời có hai dòng kết quả theo hai `package_id` nếu cả hai kiện thực sự tham gia. Vì vậy, phải phân biệt:

- **Số lượt ghé giao thực tế:** đếm các lượt giao duy nhất theo quy tắc của doanh nghiệp.
- **Số lần giao của một kiện:** đếm các lượt hợp lệ mà kiện đó thực sự tham gia.
- **Số cuộc liên hệ:** đếm riêng theo mã liên hệ, kênh và kết quả.

Không cộng số lần giao của các kiện để gọi đó là số lần giao của vận đơn. Nếu một lượt giao có hai kiện, tổng số kết quả theo kiện là hai nhưng số lượt ghé vẫn chỉ là một. BA phải ghi rõ đơn vị đếm trong cả đặc tả, báo cáo và tiêu chí nghiệm thu.

### Một chuỗi sự kiện bình thường

```text
Đơn hàng O-2202
  └─ Vận đơn V-2202
       ├─ Kiện K-2202-A
       └─ Kiện K-2202-B

Nhiệm vụ J-2202 được phân công
  → Liên hệ C-01: không bắt máy
  → Liên hệ C-02: gọi lại, không bắt máy
  → Lần giao A-01: đến điểm giao, có kết quả riêng cho từng kiện
```

Ở chuỗi này, hai liên hệ không tạo ra hai lần giao. Cũng không được tự tạo lần giao A-01 chỉ vì nhiệm vụ J-2202 đã được phân công.

## 2. Hai loại sự kiện trả lời hai câu hỏi khác nhau

### 2.1. Lần liên hệ: đã trao đổi được với ai và thống nhất được gì?

Một lần liên hệ phản ánh hoạt động giao tiếp. Kết quả có thể là không bắt máy, thuê bao không liên lạc được, tin nhắn gửi lỗi, liên hệ thành công, người nhận đề nghị đổi lịch hoặc người nhận thông báo không muốn nhận.

Các kết quả này cần được lưu đủ chi tiết để không làm mất nghĩa:

- “Không bắt máy” khác “số điện thoại không đúng”. Trường hợp thứ hai có thể cần xác minh dữ liệu, không phải cứ gọi lại nhiều lần.
- Tin nhắn đã được hệ thống tiếp nhận để gửi không đồng nghĩa người nhận đã đọc hoặc đồng ý với lịch giao.
- Người nhận đề nghị giao buổi sau là một yêu cầu thay đổi kế hoạch, không phải bằng chứng nhân viên đã đến giao.
- Người nhận nói không nhận hàng qua điện thoại có thể khởi tạo xử lý từ chối từ xa theo chính sách. Nó không biến thành một lần giao tại địa chỉ.
- Kết nối được cuộc gọi nhưng gặp nhầm người vẫn chưa xác nhận được yêu cầu của người nhận.

Không nên gộp mọi tình huống vào một mã chung `CONTACT_FAILED`. Có thể có mã tổng hợp phục vụ báo cáo, nhưng dữ kiện gốc phải giữ được kết quả cụ thể, thời điểm và đối tượng liên quan.

### 2.2. Lần giao: thao tác giao nhận thực tế nào đã được thực hiện?

Đối với chính sách minh họa trong bài học, một lượt được công nhận là **lần giao hợp lệ** khi xác định được đồng thời:

1. Có nhiệm vụ hoặc quyền thực hiện giao hợp lệ đối với kiện được xét.
2. Kiện đã được bàn giao cho người thực hiện hoặc được xác nhận sẵn sàng giao tại lượt đó; không có mâu thuẫn chưa giải quyết về việc kiện còn ở kho.
3. Người thực hiện đã đến đúng điểm giao được phép, hoặc điểm tiếp cận được quy trình chấp nhận khi không thể vào sâu hơn.
4. Đã thực hiện bước đề nghị bàn giao, hoặc gặp trở ngại thực tế tại điểm giao khiến không thể tiếp tục bước đó.
5. Có hồ sơ và bằng chứng đủ theo chính sách để xác định thời gian, địa điểm, kiện tham gia, kết quả và người chịu trách nhiệm.

Đây là tiêu chí vận hành cần được chủ quy trình phê duyệt. Ví dụ, bị chặn tại cổng khu vực có kiểm soát có được tính là một lần giao không? Cần xác định trước điểm tiếp cận được chấp nhận, lý do được dùng, cách ghi nhận và người duyệt ngoại lệ. Không yêu cầu nhân viên vào nơi cấm, xâm nhập khu vực riêng tư hay tiếp tục trong điều kiện không an toàn để đáp ứng tiêu chí đếm.

**Có mặt gần địa chỉ chưa đủ để kết luận đã giao thử.** Tọa độ có thể sai lệch, nhân viên có thể chỉ đi ngang, hoặc kiện đang ở một tuyến khác. Ngược lại, mất kết nối không đủ để phủ nhận một lần giao đã có hồ sơ ngoại tuyến và bằng chứng phù hợp. Việc công nhận cần căn cứ tổ hợp dữ kiện, không một tín hiệu đơn lẻ.

### 2.3. Ma trận phân loại

| Tình huống quan sát được | Ghi nhận liên hệ | Ghi nhận lần giao | Hệ quả chính |
|---|---|---|---|
| Nhân viên đang ở kho, gọi ba cuộc đều không có người nghe | Ba hoạt động liên hệ hoặc ba kết quả con theo mô hình đã chọn | Chưa có | Xử lý liên hệ, không tăng bộ đếm giao |
| Gọi được, người nhận hẹn ngày khác trước khi xe đến | Liên hệ thành công, yêu cầu đổi lịch | Chưa có | Xét và lưu lịch mới theo thẩm quyền |
| Nhân viên đã đến đúng điểm, mang đúng kiện, không gặp người nhận và có hồ sơ đạt tiêu chí | Có thể có liên hệ không thành công | Có một lần giao thất bại | Xử lý bước sau của lần giao thất bại |
| Đến đúng điểm, người nhận trực tiếp từ chối kiện | Có thể có hoặc không có cuộc gọi | Có một lần giao với kết quả từ chối | Áp dụng luồng từ chối theo chính sách |
| Quét mã kiện tại kho rồi chọn “không nghe máy” | Có kết quả liên hệ nếu thực sự có liên hệ | Không đủ điều kiện | Không dùng lần quét tại kho làm bằng chứng đến giao |
| Xe đi ngang khu vực, không có kiện và không thực hiện giao | Không suy ra | Không đủ điều kiện | Có thể là dữ liệu tuyến, không phải lần giao |
| Đến điểm giao, đã bàn giao hợp lệ một kiện | Có thể có liên hệ | Có một lần giao thành công cho kiện đó | Lưu bằng chứng giao và xử lý COD nếu có |

“Lần giao đã thực hiện” không đồng nghĩa “lần giao thất bại”. Lần giao có thể thành công, thất bại hoặc chứa kết quả khác nhau theo từng kiện. Bài học phân biệt **sự kiện thực hiện** với **kết quả của sự kiện**, thay vì dùng chữ “lần giao” chỉ cho thất bại.

## 3. Thiết kế trạng thái để không đánh tráo ý nghĩa

Một lỗi thường gặp là dùng chung một trường trạng thái cho mọi thứ:

```text
Đang giao → Không liên hệ được → Giao thất bại → Hoàn
```

Chuỗi trên che mất câu hỏi “đã đến điểm giao chưa?”. Hệ thống có thể tự tăng số lần giao ngay khi chọn “không liên hệ được”. Nó cũng khiến người điều phối khó phân biệt cần xác minh số điện thoại, đổi lịch hay xử lý một lần giao thực tế.

Một mô hình rõ hơn tách ít nhất ba nhóm dữ liệu:

| Nhóm | Ví dụ dữ liệu | Phạm vi quyết định |
|---|---|---|
| Trạng thái kiện và hành trình | Đang ở kho, đã xuất giao, đã giao, chờ xử lý sau giao không thành công | Kiện đang ở đâu, đang thuộc trách nhiệm ai |
| Nhật ký liên hệ | Không bắt máy, liên hệ thành công, đề nghị đổi lịch | Cần trao đổi, xác minh hoặc cập nhật kế hoạch gì |
| Hồ sơ lần giao | Đang lập, chờ xác minh, hợp lệ, bị loại; kết quả theo kiện | Có được tăng bộ đếm và kích hoạt quy trình sau lần giao không |

### 3.1. Trạng thái hiệu lực và trạng thái chờ xác minh

Trong bài học, bản ghi lần giao có thể đi theo luồng:

```mermaid
flowchart TD
    A["Tiếp nhận bản ghi từ tuyến"] --> B{"Chỉ là hoạt động liên hệ?"}
    B -->|Có| C["Lưu nhật ký liên hệ, không tăng lần giao"]
    B -->|Không| D["Lập hồ sơ lần giao và danh sách kiện tham gia"]
    D --> E{"Đủ bằng chứng và khớp chuỗi bàn giao?"}
    E -->|Chưa đủ hoặc mâu thuẫn| F["Chờ xác minh, giao người xử lý"]
    E -->|Đủ| G["Công nhận một lần theo mã lượt duy nhất"]
    F -->|Bổ sung hợp lệ| G
    F -->|Kết luận không hợp lệ| H["Không công nhận, giữ dấu vết và lý do"]
    G --> I["Cập nhật kết quả từng kiện, bộ đếm và công việc tiếp theo"]
```

Kết quả theo kiện như “đã giao”, “vắng người nhận”, “từ chối tại điểm giao” được lưu riêng với trạng thái hiệu lực của hồ sơ. Chọn một lý do trên ứng dụng chưa có nghĩa là hồ sơ đã được công nhận.

Với nghiệp vụ cho phép xác nhận ngay khi đủ dữ kiện, bước chờ xác minh có thể được xử lý tự động. Với thiếu bằng chứng, xung đột thời gian, sai địa chỉ hoặc kết quả bất thường, hồ sơ cần chờ người có thẩm quyền xử lý. Trong thời gian đó:

- Không âm thầm tính vào bộ đếm có thể dẫn đến dừng giao hoặc hoàn hàng.
- Không xóa dấu vết nhân viên đã gửi dữ liệu.
- Phải có người hoặc bộ phận nhận xử lý và lý do hồ sơ đang chờ.
- Nếu thiếu dữ kiện ảnh hưởng kế hoạch tiếp theo, tạo công việc điều phối thay vì để trạng thái chờ vô thời hạn.

### 3.2. Các bất biến nghiệp vụ

Các quy tắc nên có thể kiểm tra được bằng dữ liệu:

1. **Không có lần giao hợp lệ chỉ từ nhật ký liên hệ.**
2. **Một sự kiện gửi lại không tạo một sự kiện nghiệp vụ mới.**
3. **Một lần giao được công nhận chỉ làm tăng bộ đếm một lần cho mỗi kiện thực sự tham gia.**
4. **Kiện chưa tham gia không thừa hưởng thất bại của kiện khác.**
5. **Liên hệ đến muộn không được làm lùi trạng thái kiện đã giao hợp lệ.**
6. **Không liên lạc được không phải bằng chứng đã bàn giao hàng hoặc đã thu COD.**
7. **Sửa hoặc loại bỏ một lần giao sai phải để lại dấu vết và tính lại hệ quả liên quan.**
8. **Quyết định hoàn phải dựa trên chính sách và điều kiện được duyệt, không chỉ nhìn số dòng lịch sử.**

Nếu doanh nghiệp đặt ngưỡng số lần giao trước khi xem xét hoàn, BA cần xác định bộ đếm nào được dùng: số lần giao hợp lệ của từng kiện, trong khoảng thời gian nào, theo phiên bản chính sách nào. Không mặc định có một ngưỡng chung cho mọi dịch vụ. Cũng không tự tăng bộ đếm bằng số lần liên hệ để “đủ số lần” trước khi hoàn.

### 3.3. Cách hiểu bộ đếm

Có thể mô tả quy tắc bằng biểu thức nghiệp vụ, không phụ thuộc công nghệ:

```text
Số lần giao hợp lệ của kiện K
= số attempt_id khác nhau
  có kết quả gắn với K
  và đã được công nhận
  và chưa bị hủy hiệu lực bởi một điều chỉnh được duyệt.

Số lần giao thất bại của kiện K
= số lần giao hợp lệ của K có kết quả không bàn giao thành công
  thuộc nhóm kết quả được chính sách xác định là thất bại.
```

Hai chỉ số này không luôn bằng nhau: một lần giao thành công vẫn là một lần giao đã thực hiện nhưng không phải lần giao thất bại. Nếu chính sách tách các trường hợp như hẹn lại tại điểm giao khỏi nhóm thất bại tính ngưỡng, phải ghi rõ thay vì tự suy đoán từ tên trạng thái.

## 4. Bằng chứng và dữ liệu tối thiểu để phân biệt đúng

### 4.1. Không gom mọi dấu vết vào “bằng chứng giao hàng”

Bằng chứng giao hàng thành công, thường gọi là POD, xác nhận việc bàn giao theo quy trình. Nó khác với bằng chứng đã đến giao nhưng không bàn giao được. Một cuộc gọi không bắt máy không phải POD. Ảnh một cánh cổng cũng không tự chứng minh kiện đã được bàn giao cho người nhận.

| Nguồn dữ liệu | Có thể giúp xác định | Không tự chứng minh |
|---|---|---|
| Nhật ký cuộc gọi, tin nhắn hợp lệ | Có hoạt động liên hệ, kênh, thời gian, kết quả kỹ thuật | Nhân viên đã đến nơi, người nhận đồng ý, hàng đã giao |
| Nhật ký quét mã xuất giao | Kiện đã đi vào công đoạn xuất giao, người hoặc điểm quét | Kiện đã được đưa đến đúng địa chỉ |
| Nhật ký bàn giao tuyến | Trách nhiệm và danh sách kiện đã nhận | Từng kiện đều đã tham gia một lần giao |
| Dấu vết có mặt tại điểm giao | Hỗ trợ đối chiếu vị trí và thời gian của lượt đến | Đã đề nghị bàn giao hoặc đã thu tiền |
| Hồ sơ lý do không giao được | Tường trình và phân loại trở ngại | Tính đúng đắn nếu không có dữ kiện đối chiếu cần thiết |
| POD phù hợp quy trình | Hỗ trợ xác nhận bàn giao thành công cho kiện hoặc phần được phép giao | Số tiền thực thu, trừ khi quy trình có bằng chứng thu riêng |
| Bản ghi thu tiền và bảng kê COD | Số tiền khai thu, đã bàn giao, chênh lệch cần xử lý | Một cuộc liên hệ thất bại là một lần giao |

Bằng chứng phải gắn đúng đối tượng. POD cho kiện A không thay thế kết quả kiện B. Nhật ký quét của nhân viên khác không chứng minh nhân viên hiện tại đã mang kiện theo nếu chưa có bàn giao trách nhiệm tương ứng.

### 4.2. Các trường dữ liệu cần thống nhất

| Nhóm bản ghi | Trường nghiệp vụ cần có hoặc cần làm rõ |
|---|---|
| Liên hệ | Mã liên hệ; nhiệm vụ hoặc kiện liên quan; người thực hiện; kênh; thời điểm phát sinh; thời điểm hệ thống nhận; kết quả; nội dung hẹn hoặc yêu cầu nếu có; tham chiếu lần giao nếu liên hệ diễn ra trong lần đó |
| Lần giao | Mã lần giao; mã nhiệm vụ; người thực hiện; điểm giao được phép; thời gian thực hiện; thời gian nhận dữ liệu; tình trạng xác minh; lý do công nhận hoặc không công nhận; tham chiếu bằng chứng |
| Kết quả theo kiện | Mã lần giao; mã kiện; mức độ tham gia; kết quả; lý do không bàn giao; bằng chứng bàn giao nếu thành công; quy định COD áp dụng |
| Sự kiện kỹ thuật hỗ trợ | Mã sự kiện duy nhất; nguồn gửi; thiết bị hoặc phiên làm việc; số thứ tự sự kiện nếu có; dấu hiệu gửi lại; tham chiếu bản ghi gốc |
| Điều chỉnh | Bản ghi gốc; nội dung trước và sau; lý do; người đề nghị; người duyệt nếu cần; thời gian; tác động đến bộ đếm và quy trình tiếp theo |

Mã đơn hàng và mã vận đơn phục vụ liên kết, nhưng không thay cho mã kiện khi kết quả giao khác nhau. Tên trường có thể khác theo hệ thống; ý nghĩa và quy tắc liên kết phải nhất quán giữa ứng dụng giao nhận, điều phối và báo cáo.

Không thu thập dữ liệu cá nhân quá mức chỉ để chứng minh một lần giao. Phải dùng loại bằng chứng được phép, giới hạn người xem theo vai trò và xác định thời gian lưu phù hợp chính sách. Không yêu cầu chụp giấy tờ, ghi âm hoặc chụp bên trong nhà như một điều kiện mặc định nếu quy trình không cho phép hoặc không cần thiết.

### 4.3. Ghi nhận trách nhiệm khi chưa giao được

Kết quả “người nhận vắng mặt” không giải phóng trách nhiệm giữ hàng của nhân viên. Sau lần giao, vẫn phải biết:

- Kiện tiếp tục trên tuyến, được giữ theo quy trình hay được đưa về điểm xử lý nào.
- Ai đang chịu trách nhiệm đối với kiện.
- Có lần quét hoặc bảng kê bàn giao nào xác nhận chuyển trách nhiệm.
- Kiện sẽ được giao lại, chờ lịch mới hay chuyển luồng khác theo quyết định nào.

Chuyển trạng thái sang “giao thất bại” không thay thế việc bàn giao hàng về kho. Tương tự, việc hệ thống chưa công nhận lần giao không cho phép bỏ qua việc đối soát kiện khi kết thúc tuyến.

## 5. Sản phẩm mẫu: cùng một vận đơn nhưng không cùng kết quả

### 5.1. Dữ kiện và chính sách minh họa

Đơn O-2202 gồm hai kiện nguyên vẹn:

| Kiện | Vận đơn | COD được thu khi giao hợp lệ |
|---|---|---:|
| K-2202-A | V-2202 | 400.000 đồng |
| K-2202-B | V-2202 | 600.000 đồng |

Tổng COD của đơn là **1.000.000 đồng**. Trong ví dụ này, người bán đã cho phép giao riêng từng kiện và phân bổ COD như bảng. Không cho phép tự mở kiện để giao bớt bên trong. Nếu doanh nghiệp không có thỏa thuận giao riêng và phân bổ COD, không được áp dụng cách thu của ví dụ một cách máy móc.

Chính sách minh họa bổ sung:

- Chỉ lần giao được công nhận mới tăng bộ đếm theo kiện.
- Một lần đến điểm giao có một mã lần giao, mỗi kiện tham gia có kết quả riêng.
- Người nhận hẹn lại từ xa không được tính là một lần giao.
- Bản ghi ngoại tuyến được lưu với thời điểm phát sinh và được kiểm tra khi đồng bộ.
- Ngưỡng dừng giao hoặc hoàn không được đặt trong bài toán này; mọi quyết định hoàn vẫn cần quy tắc và thẩm quyền riêng.

### 5.2. Nhật ký ngày thứ nhất

Các mốc giờ dưới đây cùng ngày, cùng múi giờ và chỉ phục vụ tình huống giả lập.

| Giờ phát sinh | Sự kiện | Điều được phép kết luận |
|---|---|---|
| 08:00 | Hai kiện được bàn giao từ kho cho nhân viên tuyến T-22 theo bảng kê BK-22 | Nhân viên nhận trách nhiệm giữ hai kiện |
| 08:15 | C-01: gọi người nhận tại kho, không bắt máy | Có một liên hệ thất bại, chưa có lần giao |
| 08:20 | C-02: gọi lại, vẫn không bắt máy | Có thêm một liên hệ thất bại, số lần giao vẫn bằng 0 |
| 09:40 | A-01: đến điểm giao được phép với cả hai kiện; người nhận tiếp nhận giao | Có thể lập hồ sơ một lượt giao với hai kết quả theo kiện |
| 09:45 | K-2202-A được bàn giao hợp lệ, có POD; thu 400.000 đồng theo phân bổ | Kết quả A thành công, có khoản COD phát sinh cần đối soát |
| 09:47 | Người nhận trực tiếp đề nghị nhận K-2202-B vào ngày sau; ghi nhận theo quy trình | B đã tham gia lượt giao nhưng chưa bàn giao; lý do hẹn lại tại điểm giao |
| 10:10 | Hồ sơ A-01 đạt tiêu chí và được công nhận | Mỗi kiện có một lần giao hợp lệ; A và B có kết quả khác nhau |
| 16:30 | K-2202-B được bàn giao lại kho theo bảng kê BK-23 | Trách nhiệm giữ B chuyển từ nhân viên sang kho khi bàn giao được xác nhận |

Sau khi A-01 được công nhận:

| Chỉ tiêu | Giá trị đúng |
|---|---:|
| Liên hệ không thành công đã ghi nhận | 2 |
| Lượt ghé giao được công nhận | 1 |
| Số lần giao hợp lệ của K-2202-A | 1 |
| Số lần giao hợp lệ của K-2202-B | 1 |
| Số kiện đã bàn giao thành công | 1 |
| Số kiện chưa bàn giao | 1 |
| COD khai thu từ bàn giao đã xác nhận | 400.000 đồng |
| COD còn gắn với kiện chưa giao | 600.000 đồng |

Không thể gọi vận đơn này là “giao thất bại toàn bộ”. Cũng không được coi vận đơn đã giao xong chỉ vì kiện A có POD. Trạng thái tổng hợp phù hợp có thể là “đã giao một phần, còn một kiện chờ xử lý”, nhưng tên hiển thị cụ thể do doanh nghiệp quyết định.

Hai cuộc gọi trước đó không làm số lần giao của mỗi kiện thành ba. Nếu chính sách phân loại hẹn lại tại điểm giao là một nhóm riêng không tính vào ngưỡng thất bại, B vẫn có một lần giao đã thực hiện nhưng bộ đếm thất bại tính ngưỡng có thể khác. Điều này phải được đặc tả rõ.

### 5.3. Ngày thứ hai: chỉ có cuộc gọi hẹn lại

Ngày sau, trước khi xuất tuyến mới, người điều phối gọi người nhận qua C-03. Người nhận hẹn thêm một ngày. K-2202-B vẫn ở kho và chưa được đưa đến địa chỉ.

Kết quả đúng:

- Ghi một liên hệ thành công kèm yêu cầu đổi lịch.
- Cập nhật kế hoạch nếu người điều phối có quyền và lịch mới được chấp nhận.
- Không tạo A-02 chỉ để lưu một cuộc gọi.
- Số lần giao hợp lệ của B vẫn là 1.
- Kho vẫn chịu trách nhiệm giữ B cho đến khi có lần bàn giao tiếp theo.
- Không phát sinh thêm COD vì chưa có giao hay khoản thu thực tế mới.

Nếu sau đó B thực sự được mang đến giao và đủ tiêu chí công nhận, mới phát sinh lượt giao tiếp theo của B. Kiện A đã giao không tham gia và không bị tăng bộ đếm theo B.

### 5.4. Đối soát COD không phụ thuộc vào nhãn liên hệ

Giả sử ngày thứ nhất nhân viên khai đã thu 400.000 đồng cho A nhưng chỉ bàn giao 390.000 đồng trên bảng kê COD. Chênh lệch là:

```text
400.000 đồng phải bàn giao − 390.000 đồng đã bàn giao
= 10.000 đồng thiếu cần xử lý.
```

Chênh lệch này mở công việc đối soát theo trách nhiệm thu và bàn giao tiền. Không sửa A-01 thành “không liên hệ được” để làm mất khoản phải bàn giao. Cũng không tự thu thêm 10.000 đồng từ người nhận ở lần giao B nếu chưa có căn cứ và thẩm quyền xử lý.

Cần giữ riêng ba sự thật: A đã được bàn giao ra sao; khoản tiền nào đã thu; khoản tiền nào đã được bàn giao vào bảng kê. Mỗi sự thật cần bằng chứng tương ứng. Một sai lệch ở dòng tiền không tự phủ nhận lần giao thực tế, nhưng có thể yêu cầu xác minh bổ sung kết quả hoặc khoản thu.

### 5.5. Hồ sơ đầu ra và lý do thiết kế

Điểm chốt của vòng xử lý này là sau cuộc gọi C-03 ngày thứ hai, không phải sau khi toàn đơn đã giao xong. Sản phẩm nghiệp vụ hoàn chỉnh để bàn giao cho điều phối và đối soát gồm:

| Thành phần đầu ra | Kết quả được chốt từ dữ kiện ví dụ |
|---|---|
| Nhật ký liên hệ | C-01 và C-02 không bắt máy; C-03 liên hệ được và đề nghị đổi lịch; tổng 3 liên hệ, 2 liên hệ thất bại |
| Hồ sơ lượt giao | A-01 được công nhận, tham chiếu J-2202, BK-22 và hai dòng kết quả K-2202-A/B; không có A-02 từ C-03 |
| K-2202-A | Đã giao, có POD tham chiếu đúng kiện; số lần giao hợp lệ = 1; COD khai thu = 400.000 đồng |
| K-2202-B | Chưa giao, hẹn lại tại điểm giao ở A-01; số lần giao hợp lệ = 1; kho giữ theo BK-23; COD chưa thu = 600.000 đồng |
| Đối soát tiền trong nhánh mục 5.4 | Phải bàn giao 400.000 đồng, bảng kê xác nhận 390.000 đồng; thiếu 10.000 đồng, mở việc đối soát cho bộ phận thu hộ; không chuyển phần thiếu sang B |
| Công việc tiếp theo | Điều phối tiếp nhận yêu cầu lịch mới từ C-03, xác nhận lịch theo quyền trước khi lập nhiệm vụ mới; kho tiếp tục giữ B đến khi bàn giao có xác nhận |
| Trạng thái tổng hợp | Giao một phần, còn B chờ xử lý; chưa kết luận hoàn vì ví dụ không cung cấp ngưỡng hoặc quyết định hoàn |

Ba lựa chọn thiết kế có chủ đích:

1. **Tách mã lượt với dòng kết quả kiện:** A-01 được đếm một lượt ghé, còn từng kiện có một lần tham gia. Thiết kế này tránh vừa đếm đôi lượt ghé vừa bỏ sót B khi A đã giao.
2. **Tách tính hiệu lực khỏi lý do kết quả:** Chỉ hồ sơ được công nhận mới tác động bộ đếm. Nhờ đó có thể giữ dữ liệu ngoại tuyến hoặc hồ sơ thiếu bằng chứng mà không đẩy sớm kiện sang luồng dừng giao.
3. **Tách giao hàng, giữ hàng và tiền:** POD của A, BK-23 của B và bảng kê COD trả lời ba câu hỏi khác nhau. Thiết kế này bảo toàn trách nhiệm vật lý lẫn khoản phải bàn giao khi xuất hiện thiếu tiền.

**Nhánh biên:** Nếu chỉ A được bàn giao ra tuyến còn B vẫn ở kho, không được áp dụng kết quả “B đã tham gia A-01” của nhánh chính. Khi đó chỉ A tăng một lần giao, B giữ bộ đếm trước đó; mọi bản ghi khai B đã đến giao phải chờ xác minh. Đây là nhánh thay thế, không cộng dồn vào các kết quả trong bảng trên.

## 6. Quét trùng, sai thứ tự và mất kết nối ảnh hưởng cách đếm thế nào?

### 6.1. Gửi lại cùng một sự kiện

Ứng dụng gửi sự kiện S-101 ghi nhận kết quả lần giao A-01 nhưng chưa nhận phản hồi. Nhân viên bấm lại hoặc ứng dụng tự gửi lại S-101 khi có mạng.

Nếu hệ thống tạo một lần giao mới cho mỗi lần nhận thông điệp, số lần giao bị tăng sai. Quy tắc cần đạt là **một tác động nghiệp vụ cho một sự kiện đã xác định**, dù thông điệp được truyền nhiều lần.

- Cùng mã sự kiện và cùng nội dung: nhận diện là gửi lại, trả về kết quả đã ghi nhận, không tăng bộ đếm.
- Cùng mã sự kiện nhưng nội dung khác: đánh dấu xung đột; không âm thầm ghi đè.
- Khác mã sự kiện nhưng nghi cùng một lượt giao: kiểm tra nhiệm vụ, người thực hiện, thời gian, địa điểm và kiện; chuyển xác minh nếu chưa đủ căn cứ.
- Hai lần đến thực sự khác nhau: phải có hồ sơ phân biệt được hai lượt, không bị gộp chỉ vì cùng kiện và cùng ngày.

Quét mã hai lần liên tiếp tại cửa nhà không tạo hai lần giao. Nhưng “mỗi ngày chỉ được có một lần giao cho một kiện” cũng không phải quy tắc mặc định đúng: doanh nghiệp có thể cho phép quay lại giao thực sự trong ngày. BA phải làm rõ tiêu chí phân biệt lượt mới với thao tác bổ sung cho lượt cũ.

### 6.2. Thời điểm phát sinh khác thời điểm hệ thống nhận

Một tình huống ngoại tuyến cho K-2202-B ở lần giao sau:

| Sự kiện | Giờ phát sinh tại hiện trường | Giờ hệ thống nhận | Ý nghĩa |
|---|---|---|---|
| A-02: đã đến giao, người nhận vắng mặt; hồ sơ đủ theo chính sách | 14:00 | 15:05 | Ứng viên một lần giao thực tế |
| C-04: cuộc gọi tại điểm giao không được bắt máy | 14:02 | 15:06 | Liên hệ thuộc A-02, không phải lần giao thứ hai |
| Sự kiện gửi lại A-02 | 14:00 | 15:08 | Không tăng bộ đếm lần nữa |

Sau xác minh, A-02 được công nhận một lần. Số lần giao hợp lệ của B tăng từ 1 lên 2, không tăng lên 4. Nhãn “không bắt máy” của C-04 là kết quả liên hệ đi kèm, không thay thế lý do và hồ sơ của A-02.

BA cần yêu cầu lưu cả thời điểm phát sinh lẫn thời điểm tiếp nhận. Lịch sử hiển thị phải cho thấy dữ liệu đồng bộ muộn, tránh khiến điều phối hiểu rằng nhân viên đến nơi vào 15:05. Đồng thời, không tin tuyệt đối vào đồng hồ thiết bị: khi có chênh lệch bất thường, dữ liệu cần được đối chiếu và xác minh.

### 6.3. Dữ liệu đến sai thứ tự

Giả sử một kiện khác đã giao thành công lúc 11:00 và được hệ thống xác nhận ngay. Đến 11:15, hệ thống mới nhận nhật ký “không bắt máy” phát sinh lúc 10:30.

Cách xử lý đúng là bổ sung cuộc liên hệ vào lịch sử theo thời điểm phù hợp, không chuyển kiện từ “đã giao” về “không liên hệ được”. Không dùng quy tắc “sự kiện nhận sau ghi đè trạng thái trước” cho các loại sự kiện khác nghĩa nhau.

Nếu hệ thống nhận sự kiện đến giao trước sự kiện xuất kho do mạng chậm, có thể tạm giữ hồ sơ để đối chiếu chuỗi bàn giao. Không tự kết luận nhân viên khai gian, cũng không bỏ qua mâu thuẫn. Cần phân biệt thiếu dữ liệu vì đến muộn với việc thực sự không có kiện để giao.

### 6.4. Điều chỉnh lần giao bị ghi sai

Một nhân viên chọn nhầm “đã đến giao” khi chỉ gọi từ kho. Khi phát hiện:

1. Xác định bản ghi gốc và kiện bị tác động.
2. Lưu đề nghị điều chỉnh cùng lý do, không xóa lịch sử gốc.
3. Người có thẩm quyền công nhận điều chỉnh theo quy trình.
4. Chuyển hồ sơ lần giao sai sang không còn hiệu lực tính đếm.
5. Giữ hoặc bổ sung bản ghi liên hệ đúng sự thật nếu có.
6. Tính lại bộ đếm, báo cáo và các công việc được sinh từ lần giao sai.
7. Chặn hoặc thu hồi yêu cầu hoàn, phí hay thông báo chưa thực hiện nếu chúng chỉ dựa trên bản ghi sai; các tác động đã xảy ra cần quy trình xử lý riêng.

Không sửa bằng cách giảm bộ đếm thủ công rồi để nguyên hồ sơ đang được công nhận. Nếu dữ liệu gốc và bộ đếm mâu thuẫn, lần tổng hợp sau có thể tái tạo lỗi.

## 7. Quyết định vận hành và ranh giới trách nhiệm

### 7.1. Sau một lần liên hệ thất bại

Tùy quy trình và kế hoạch đã cam kết, bước tiếp theo có thể là thử kênh được phép khác, xác minh thông tin, giữ lịch giao hoặc chuyển điều phối. Không mặc định “không gọi được thì không được đi giao”, cũng không mặc định “phải đi giao bất kể thông tin sai”. BA cần làm rõ trường hợp nào bắt buộc xác nhận trước khi xuất tuyến.

Nếu thiếu xác nhận khiến chuyến giao bị tạm dừng, hệ thống nên thể hiện rõ **tạm dừng kế hoạch do chưa liên hệ được**, không ghi giả một lần giao thất bại. Nhờ vậy, có thể đo đúng số chuyến chưa khởi hành và số lần giao thực tế không thành công.

### 7.2. Sau một lần giao không thành công

Người điều phối cần đủ dữ kiện để quyết định giao lại, xác minh địa chỉ, chờ lịch, chuyển điểm nhận hợp lệ hay đề xuất hoàn theo thẩm quyền. Cần xác định:

- Ai sở hữu công việc xử lý tiếp theo.
- Kiện ở đâu và ai giữ.
- Có yêu cầu hoặc cam kết lịch mới nào đã được xác nhận.
- Điều kiện nào phải đủ trước khi lập nhiệm vụ giao tiếp theo.
- Trường hợp nào cần kiểm tra bằng chứng hoặc liên hệ xác minh.
- Trường hợp nào được đề xuất hoàn và ai quyết định.

Không đồng nhất quyền ghi nhận với quyền phê duyệt. Nhân viên có thể ghi nhận “người nhận từ chối tại điểm giao”; điều đó không nhất thiết trao cho nhân viên quyền kết thúc toàn bộ vận đơn, miễn khoản thu hoặc quyết định hoàn ngay.

### 7.3. Một số tình huống ranh giới cần hỏi rõ

| Tình huống | Câu hỏi BA phải chốt |
|---|---|
| Người nhận nhờ để hàng tại một vị trí khác | Điểm đó có được phép không, ai xác nhận, bằng chứng nào chứng minh bàn giao? Không tự xem là đã giao chỉ vì đã để hàng xuống |
| Người nhận báo từ chối qua điện thoại khi nhân viên còn ở kho | Có mở luồng từ chối từ xa không? Phân loại riêng thế nào để không tăng sai lần giao tại địa chỉ? |
| Nhân viên đến cổng nhưng không được vào | Điểm tiếp cận nào được chấp nhận, loại trở ngại nào cần xác minh, bằng chứng nào đủ? |
| Giao nhầm địa chỉ do dữ liệu chưa được cập nhật | Địa chỉ nào có hiệu lực tại thời điểm giao, thay đổi đã được duyệt và truyền đến tuyến chưa? |
| Hai nhân viên cùng cập nhật một kiện | Nhiệm vụ và trách nhiệm giữ kiện thuộc ai, lượt nào có thật, có phải cùng một sự kiện được ghi hai lần không? |
| Mang một trong hai kiện đến | Kiện nào tham gia, có cho phép giao riêng không, COD phân bổ ra sao? |
| Đã gặp người nhận nhưng không đủ tiền thu hộ | Kết quả giao thực tế là gì, hàng đã bàn giao chưa, xử lý thu và giữ hàng theo thẩm quyền nào? |
| Người nhận hẹn lại sau khi nhân viên đã đến | Ghi là hẹn tại điểm giao hay hẹn từ xa, có tính vào nhóm thất bại nào theo chính sách? |

Các câu hỏi này phải dẫn đến quy tắc có thể kiểm tra. Câu trả lời “tùy trường hợp” chỉ hữu ích khi tiếp tục xác định được điều kiện phân nhánh và người được quyền quyết định.

## 8. Chuyển phân biệt nghiệp vụ thành tiêu chí nghiệm thu

Tiêu chí tốt không chỉ kiểm tra nhãn trên màn hình. Nó kiểm tra dữ liệu lịch sử, bộ đếm, trạng thái theo kiện, trách nhiệm giữ hàng và tác động đến bước sau.

### Trường hợp 1: Nhiều cuộc gọi từ kho

**Cho trước:** kiện K-X đã được phân công giao; chưa có hồ sơ đến điểm giao; bộ đếm lần giao hợp lệ bằng 0.

**Khi:** nhân viên ghi ba cuộc gọi không bắt máy tại kho.

**Thì:** lưu đủ ba kết quả liên hệ; không tạo lần giao hợp lệ; bộ đếm vẫn bằng 0; không tự phát sinh yêu cầu hoàn dựa trên ba cuộc gọi. Trách nhiệm giữ kiện không đổi chỉ vì kết quả liên hệ.

### Trường hợp 2: Một lượt đến giao hợp lệ nhưng không gặp người nhận

**Cho trước:** kiện K-X có nhiệm vụ hợp lệ, nhân viên đã nhận kiện và có bộ đếm bằng 0.

**Khi:** hồ sơ chứng minh đã đến đúng điểm được phép, thực hiện bước giao theo chính sách và không gặp người nhận; hồ sơ được công nhận.

**Thì:** tạo đúng một lần giao hợp lệ với kết quả tương ứng; bộ đếm bằng 1; các cuộc gọi trong lượt đó vẫn là bản ghi liên hệ liên kết; kiện chưa được đánh dấu đã giao; công việc xử lý tiếp theo có chủ sở hữu.

### Trường hợp 3: Thiếu bằng chứng hoặc mâu thuẫn về kiện

**Cho trước:** nhân viên gửi kết quả “vắng người nhận” nhưng dữ liệu bàn giao cho thấy kiện vẫn ở kho và chưa xác minh xong.

**Khi:** hệ thống nhận hồ sơ.

**Thì:** lưu dấu vết và chuyển chờ xác minh; không tự tăng bộ đếm có hiệu lực; không tự chuyển hoàn; hiển thị lý do và đầu mối xử lý. Khi có kết luận, hệ thống áp dụng kết luận một lần và giữ lịch sử.

### Trường hợp 4: Gửi lại dữ liệu ngoại tuyến

**Cho trước:** A-X là một lượt giao thực tế, phát sinh ngoại tuyến, có mã sự kiện duy nhất.

**Khi:** thiết bị đồng bộ cùng sự kiện ba lần.

**Thì:** lịch sử nghiệp vụ chỉ có một lần giao A-X có hiệu lực; bộ đếm tăng tối đa một; vẫn truy được việc tiếp nhận hoặc gửi lại phục vụ xử lý sự cố; lần gửi lại không tạo thêm thông báo thất bại hay công việc giao lại trùng.

### Trường hợp 5: Nhật ký liên hệ đến muộn sau khi đã giao

**Cho trước:** kiện đã có POD hợp lệ và trạng thái đã giao.

**Khi:** nhật ký không bắt máy xảy ra trước thời điểm giao mới được đồng bộ.

**Thì:** thêm nhật ký liên hệ đúng ngữ cảnh thời gian; không làm lùi trạng thái đã giao; không tăng bộ đếm; không mở lại công việc giao thất bại chỉ từ nhật ký này.

### Trường hợp 6: Một lượt giao hai kiện, một kiện thành công

**Cho trước:** dữ kiện và quyền giao riêng của O-2202 như ví dụ; hai kiện đều tham gia A-01.

**Khi:** A được bàn giao với POD và thu 400.000 đồng, B hẹn lại tại điểm giao; A-01 được công nhận.

**Thì:** có một lượt giao, hai kết quả theo kiện; mỗi kiện tăng một lần giao hợp lệ; vận đơn chưa hoàn tất; chỉ ghi khoản thu thực tế 400.000 đồng; B còn COD 600.000 đồng theo phân bổ, không thừa hưởng POD của A.

### Trường hợp 7: Chỉ một kiện được mang đi

**Cho trước:** đơn có A và B, nhưng bảng kê chỉ bàn giao A cho nhân viên; B vẫn ở kho.

**Khi:** A có một lần giao không thành công được công nhận.

**Thì:** bộ đếm của A tăng một; bộ đếm của B không đổi; không tự tạo kết quả thất bại cho B chỉ vì cùng vận đơn. Mọi đề xuất xử lý toàn đơn phải kiểm tra riêng tình trạng B.

### Trường hợp 8: Lệch bàn giao COD

**Cho trước:** A đã được giao hợp lệ và khai thu 400.000 đồng.

**Khi:** bảng kê xác nhận nhân viên chỉ bàn giao 390.000 đồng.

**Thì:** ghi thiếu 10.000 đồng và chuyển đối soát theo trách nhiệm; không đổi lịch sử thành liên hệ thất bại; không xóa khoản phải bàn giao; không tự cộng thiếu hụt vào COD của B.

### Trường hợp 9: Loại bỏ một lần giao được ghi nhầm

**Cho trước:** một hồ sơ đang làm bộ đếm bằng 1 nhưng được xác minh chỉ là cuộc gọi từ kho.

**Khi:** điều chỉnh được người có thẩm quyền duyệt.

**Thì:** giữ dấu vết cũ và điều chỉnh, bộ đếm có hiệu lực về 0, bản ghi liên hệ đúng được giữ; hệ thống đánh giá lại các công việc và đề xuất đã sinh từ lần giao sai. Không xóa im lặng hoặc chỉ sửa con số tổng.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Ba cuộc gọi từ kho được ghi thành ba lần giao thất bại | Dùng kết quả liên hệ thay cho thực hiện giao; có thể chạm sai ngưỡng xem xét hoàn | Sai: mỗi cuộc gọi tăng bộ đếm. Đúng: lưu ba liên hệ, số lần giao không đổi khi chưa có lượt được công nhận |
| 2 | Có tọa độ gần địa chỉ là công nhận lần giao, dù kiện còn ở kho | Coi một tín hiệu vị trí là đủ; sai trách nhiệm tuyến và đánh giá nhân viên | Đối chiếu nhiệm vụ, danh sách bàn giao, bước giao và bằng chứng được phép; đưa hồ sơ mâu thuẫn sang chờ xác minh, không ép đi vào khu vực cấm |
| 3 | Hai lần quét hoặc hai lần gửi cùng kết quả tạo hai lượt giao | Nhầm số thông điệp với số sự kiện nghiệp vụ; phát sinh việc giao lại và thông báo trùng | Cùng mã sự kiện và nội dung thì trả lại kết quả cũ, giữ một tác động; cùng mã nhưng nội dung khác phải ghi xung đột để xử lý |
| 4 | Cuộc gọi cũ đồng bộ muộn làm kiện đã giao quay về “không liên hệ được” | Dùng dữ liệu nhận sau ghi đè bất kể loại và thời điểm; mở lại luồng thất bại sai | Lưu thời điểm phát sinh lẫn tiếp nhận; chỉ bổ sung liên hệ vào lịch sử, không thay thế kết quả giao có POD hợp lệ |
| 5 | A có POD nên cả A và B cùng được đánh dấu đã giao, hoặc B bị tăng lần khi chỉ mang A | Tổng hợp từ vận đơn xuống kiện thay vì từ kiện lên vận đơn; mất dấu kiện chưa giao | Lưu danh sách kiện thực sự tham gia mỗi lượt, kết quả và POD riêng; B không tham gia thì bộ đếm không đổi |
| 6 | Thiếu tiền bàn giao COD thì sửa lần giao thành “không nghe máy”, hoặc giảm bộ đếm bằng tay | Gộp dòng tiền và giao hàng, bỏ qua dấu vết; mất khoản phải thu và có thể tái sinh lỗi báo cáo | Giữ kết quả giao đúng; mở việc đối soát tiền riêng. Nếu lần giao thật sự sai, dùng điều chỉnh được duyệt, tính lại bộ đếm và đánh giá các hệ quả đã phát sinh |

## Bài thực hành

Các bài độc lập, dùng dữ liệu giả lập và chính sách công nhận của bài học. Không cộng bộ đếm hay COD giữa các bài. Với tình huống thiếu dữ kiện, hãy ghi rõ điều kiện cần xác minh thay vì tự coi đã giao hoặc tự đặt ngưỡng hoàn.

### Bài 1. Phân loại chuỗi sự kiện trong ngày

Kiện K-Z có bộ đếm lần giao hợp lệ bằng 0 vào đầu ngày. Các sự kiện độc lập về loại nhưng cùng thuộc hành trình kiện này:

1. 08:10, nhân viên gọi từ kho, không ai nghe.
2. 08:15, nhân viên gọi lại, người nhận hẹn buổi chiều.
3. 14:00, nhân viên đã nhận kiện theo bảng kê và đến đúng điểm giao; người nhận vắng mặt. Hồ sơ đủ tiêu chí, được công nhận là A-Z1.
4. 14:02, cuộc gọi tại điểm giao không ai nghe, được liên kết với A-Z1.
5. 15:00, ứng dụng gửi lại cùng sự kiện A-Z1 do chưa nhận được phản hồi.
6. 16:00, điều phối ghi “dự kiến giao ngày sau”, chưa có lượt đến giao mới.

Hãy xác định: số hoạt động liên hệ, số liên hệ không thành công, số lần giao hợp lệ, sự kiện nào làm tăng bộ đếm và liệu có thể kết luận đủ điều kiện hoàn chỉ từ dữ kiện này hay không.

### Bài 2. Đồng bộ muộn và xung đột cùng mã

Kiện K-M có số lần giao hợp lệ đầu ngày bằng 0. Nhiệm vụ J-M được giao cho nhân viên N-M. Nhật ký hệ thống nhận theo thứ tự:

| Nhận lúc | Dữ liệu phát sinh tại hiện trường |
|---|---|
| 15:00 | S-M1: A-M1 lúc 13:20, đã đến điểm được phép và không gặp người nhận; thiếu dữ liệu bàn giao kiện nên chờ xác minh |
| 15:02 | S-M1 gửi lại, nội dung không đổi |
| 15:05 | Bảng kê BK-M được đồng bộ, xác nhận N-M nhận K-M lúc 12:30; cùng các bằng chứng được phép khác, đủ tiêu chí công nhận A-M1 |
| 15:07 | C-M1: cuộc gọi không bắt máy lúc 13:21, liên kết A-M1 |
| 15:09 | S-M1 gửi lại nhưng đổi kết quả thành “đã giao”; không có POD hoặc đề nghị điều chỉnh được duyệt |

Yêu cầu: Lập bảng đầu ra tại năm mốc nhận dữ liệu, gồm trạng thái hiệu lực A-M1, bộ đếm K-M và xử lý dữ kiện vừa nhận. Nêu kết quả theo kiện cuối cùng, số liên hệ và công việc cần giao người xử lý; không viết mã kỹ thuật.

### Bài 3. Giao một phần và đối soát tiền

Đơn O-N, vận đơn V-N gồm K-N-A và K-N-B; người bán cho phép giao riêng nguyên kiện, COD phân bổ A = 250.000 đồng, B = 450.000 đồng. Cả hai kiện có bộ đếm ban đầu bằng 0. Bảng kê BK-N chỉ bàn giao A cho nhân viên; B vẫn ở kho. Nhân viên mang A đến đúng điểm, bàn giao thành công có POD, thu đủ 250.000 đồng và hồ sơ A-N1 được công nhận. Trên đường đi có một cuộc gọi không bắt máy. Cuối tuyến, bảng kê COD xác nhận nhân viên nộp 240.000 đồng, không có khoản miễn giảm hoặc bù trừ.

Yêu cầu: Lập bảng hai dòng theo kiện gồm kết quả, số lần giao, người giữ hàng hoặc bằng chứng đã bàn giao, COD đã thu và COD chưa thu. Tính chênh lệch tiền phải bàn giao; đề xuất trạng thái tổng hợp vận đơn và hai công việc tiếp theo có bộ phận chịu trách nhiệm. Nêu rõ vì sao không được tăng lần giao cho B hoặc thu phần thiếu tiền từ người nhận khi giao B.

### Bài 4. Điều chỉnh sai và công nhận điểm tiếp cận

Kiện K-Q có bộ đếm bằng 1 chỉ vì A-Q1 đã được công nhận nhầm từ một cuộc gọi tại kho. Một đề xuất hoàn do A-Q1 sinh ra đang chờ duyệt; chưa bàn giao kiện sang luồng hoàn. Kiện vẫn do kho giữ. Giám sát có thẩm quyền vừa duyệt điều chỉnh hủy hiệu lực tính đếm của A-Q1, giữ nhật ký cuộc gọi đúng thực tế.

Sau đó K-Q được bàn giao hợp lệ cho một nhiệm vụ mới. Nhân viên đến cổng khu vực có kiểm soát, bị từ chối cho vào và lập hồ sơ A-Q2; không bàn giao kiện, không thu COD. Quy trình dịch vụ chưa quy định cổng này có phải điểm tiếp cận được chấp nhận hay không, không có dữ kiện nào khác đủ để kết luận. Điều phối được giao tiếp nhận hồ sơ A-Q2.

Yêu cầu: Viết bốn tiêu chí Cho trước–Khi–Thì có đánh số về: (1) điều chỉnh A-Q1 và bộ đếm, (2) đề xuất hoàn chưa duyệt, (3) xử lý A-Q2 khi chính sách chưa rõ, (4) kết luận nếu người có thẩm quyền xác nhận điểm tiếp cận cùng các bằng chứng đáp ứng tiêu chí. Nêu người giữ kiện sau A-Q2 và cách chuyển trách nhiệm nếu nhân viên đưa kiện về kho.

## Câu hỏi tự kiểm tra

1. Một lần giao được công nhận nhưng không giao thành công có nhất thiết cùng nghĩa với một lần liên hệ thất bại không? Vì sao?
2. Vì sao phải giữ mã lượt giao và mã kiện riêng khi một lượt mang hai kiện?
3. Ứng dụng thông báo tin nhắn đã gửi có chứng minh người nhận đồng ý đổi lịch hoặc nhân viên đã đến giao không?
4. Nếu một kiện có hai lượt đến giao thực sự khác nhau trong cùng ngày, có nên gộp chỉ vì cùng ngày và cùng mã kiện không?
5. Hồ sơ bị loại khỏi bộ đếm có đồng nghĩa được xóa lịch sử và bỏ kiểm tra hàng cuối tuyến không?
6. Bằng chứng nào nên được yêu cầu cho lần giao không thành công mà vẫn tránh thu thập dữ liệu cá nhân quá mức?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

- Có **3 hoạt động liên hệ đã được xác nhận**: 08:10, 08:15 và 14:02. Mốc 16:00 chỉ có ghi chú kế hoạch, không có dữ kiện về một hoạt động liên hệ mới; không tự biến một ghi chú kế hoạch thành cuộc gọi.
- Trong 3 liên hệ đã xác nhận, có **2 lần không thành công**: 08:10 và 14:02. Cuộc gọi 08:15 thành công và có yêu cầu hẹn.
- Có **1 lần giao hợp lệ**, là A-Z1. Cuộc gọi tại điểm giao không tạo thêm lần giao, gửi lại dữ liệu không tạo thêm lần giao, kế hoạch ngày sau chưa phải một lần giao.
- Chỉ việc A-Z1 được công nhận mới làm bộ đếm tăng từ 0 lên 1 trong dữ kiện này.
- Không thể kết luận đủ điều kiện hoàn vì chưa có quy tắc ngưỡng, điều kiện và quyết định hoàn được áp dụng. “Có một lần giao thất bại” không đồng nghĩa “phải hoàn”.

Điểm quan trọng là chỉ khẳng định sự kiện có dữ kiện hỗ trợ. Không suy ra đã gọi từ một ghi chú lịch, đã đến giao từ một cuộc gọi, hoặc đã hoàn tất giao nhận từ một lần quét mã.

### Bài 2

| Mốc nhận | Hiệu lực A-M1 | Bộ đếm K-M | Kết quả xử lý |
|---|---|---:|---|
| 15:00 | Chờ xác minh | 0 | Giữ hồ sơ và bằng chứng, giao điều phối xác minh chuỗi bàn giao; chưa cho tác động ngưỡng xử lý |
| 15:02 | Chờ xác minh | 0 | Nhận diện gửi lại S-M1, không tạo lượt hoặc công việc trùng |
| 15:05 | Được công nhận | 1 | BK-M phát sinh trước lượt đến giao giải quyết phần thiếu; đủ các tiêu chí còn lại nên công nhận đúng một lần |
| 15:07 | Được công nhận | 1 | Thêm C-M1 vào lịch sử theo giờ phát sinh, gắn A-M1; một cuộc gọi không tạo thêm lượt |
| 15:09 | Giữ hiệu lực đã công nhận; có xung đột cần xử lý | 1 | Không ghi đè kết quả bằng nội dung mới cùng mã; giữ dấu vết, chuyển điều phối hoặc giám sát xác minh theo quyền |

Kết quả cuối theo dữ kiện đã công nhận vẫn là không gặp người nhận, chưa giao; có một liên hệ không thành công. Chưa có POD hoặc điều chỉnh hợp lệ nên không chuyển thành đã giao. Bộ đếm dựa trên lượt có hiệu lực chứ không dựa trên năm thông điệp; thời gian nhận BK-M muộn không làm mất sự kiện nhận kiện lúc 12:30.

### Bài 3

| Kiện | Kết quả | Số lần giao | Trách nhiệm hoặc bằng chứng | COD đã thu | COD chưa thu |
|---|---|---:|---|---:|---:|
| K-N-A | Đã giao | 1 | POD gắn A-N1 và đúng K-N-A xác nhận bàn giao | 250.000 đồng | 0 đồng |
| K-N-B | Chưa giao, chưa tham gia lượt | 0 | Kho vẫn giữ, không có bàn giao ra tuyến | 0 đồng | 450.000 đồng |

Tiền thiếu bàn giao = 250.000 − 240.000 = **10.000 đồng**. Vận đơn giao một phần, còn B chưa giao; không phải thất bại toàn bộ hay đã hoàn tất. Hai công việc: bộ phận thu hộ tiếp nhận đối soát khoản thiếu của nhân viên theo bảng kê; điều phối lập kế hoạch cho B và phối hợp kho bàn giao trước lần xuất tuyến tiếp theo. Một cuộc gọi không tạo lượt, còn B không có bằng chứng tham gia nên không tăng bộ đếm. Người nhận đã trả đủ phần của A; khoản nhân viên nộp thiếu không làm COD của B tăng thành 460.000 đồng.

### Bài 4

1. **Cho trước** A-Q1 là nguồn duy nhất làm bộ đếm bằng 1 và điều chỉnh đã được giám sát duyệt. **Khi** áp dụng điều chỉnh. **Thì** A-Q1 không còn hiệu lực tính đếm, bộ đếm về 0, giữ bản ghi gốc, lý do, người duyệt và nhật ký liên hệ; không chỉ sửa con số tổng vì tổng phải truy về hồ sơ có hiệu lực.
2. **Cho trước** đề xuất hoàn chưa duyệt, chỉ dựa trên A-Q1. **Khi** A-Q1 mất hiệu lực. **Thì** chặn hoặc thu hồi đề xuất theo quy trình và lưu lý do, không tự phát lệnh hoàn; căn cứ của đề xuất đã không còn và hàng chưa chuyển sang luồng hoàn.
3. **Cho trước** A-Q2 phát sinh tại cổng chưa được chính sách xác định là điểm tiếp cận hợp lệ. **Khi** tiếp nhận hồ sơ. **Thì** chờ xác minh với điều phối là đầu mối, bộ đếm vẫn 0, lưu chứng cứ tối thiểu được phép và yêu cầu quyết định của chủ quy trình; không ép nhân viên vượt cổng hoặc tự coi chỉ là cuộc gọi.
4. **Cho trước** người có thẩm quyền xác nhận cổng là điểm tiếp cận được chấp nhận trong trường hợp này, và hồ sơ A-Q2 đáp ứng đầy đủ tiêu chí. **Khi** công nhận A-Q2. **Thì** tăng từ 0 lên 1 đúng một lần, kết quả chưa bàn giao, COD thực thu bằng 0; lưu quyết định làm căn cứ, không phục hồi hiệu lực A-Q1. Nếu không được chấp nhận, giữ dấu vết kết luận và không tăng bộ đếm, vì đến cổng không mặc nhiên đủ điều kiện.

Sau A-Q2, nhân viên vẫn giữ và chịu trách nhiệm với K-Q cho đến khi có bàn giao khác được xác nhận. Nếu về kho, cần quét đối chiếu kiện, bảng kê và xác nhận kho nhận thì mới chuyển trách nhiệm; thay đổi nhãn giao thất bại không thay thế bàn giao vật lý.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. **Không.** Lần giao phản ánh hoạt động giao nhận đáp ứng tiêu chí, còn liên hệ phản ánh giao tiếp. Nhân viên có thể đã đến và thực hiện bước giao dù không gọi được, hoặc chỉ gọi từ kho mà chưa thực hiện giao.
2. **Để đếm và xác định kết quả ở đúng cấp.** Một lượt ghé có thể có hai dòng kiện nhưng chỉ một lượt; từng kiện có thể giao thành công hoặc hẹn lại khác nhau. Dùng riêng hai mã ngăn POD của kiện này bị áp cho kiện khác.
3. **Không.** Trạng thái gửi chỉ hỗ trợ xác nhận hoạt động liên lạc ở mức tương ứng, không phải sự đồng ý của đúng người nhận và không chứng minh có mặt tại điểm giao. Yêu cầu đổi lịch cần dữ kiện xác nhận theo quy trình.
4. **Không tự gộp.** Cần tiêu chí phân biệt lượt thực tế, nhiệm vụ, kiện và bằng chứng; hai lượt thực sự đủ điều kiện có thể được công nhận riêng nếu chính sách cho phép. Chỉ chống gửi lại dữ liệu, không xóa một hoạt động giao thực tế chỉ vì trùng ngày.
5. **Không.** Loại khỏi bộ đếm là thay đổi hiệu lực của hồ sơ, không xóa dấu vết trách nhiệm. Kiện vẫn cần đối chiếu và bàn giao cuối tuyến; các đề xuất hoặc báo cáo phát sinh từ hồ sơ sai phải được đánh giá lại.
6. **Dùng tổ hợp tối thiểu phù hợp chính sách:** nhiệm vụ hợp lệ, tham chiếu bàn giao kiện, thời gian và điểm tiếp cận được phép, kết quả và lý do, người thực hiện, tham chiếu bằng chứng đủ để đối chiếu. Không mặc định yêu cầu giấy tờ tùy thân, ghi âm hay ảnh trong nhà; giới hạn người xem và thời gian lưu vì mục tiêu là chứng minh sự kiện nghiệp vụ, không thu thập đời tư.

</details>

## Checklist nghiệm thu

- [ ] Nhật ký liên hệ và hồ sơ lần giao tách riêng; thử ghi ba cuộc gọi từ kho không tạo lần giao hoặc yêu cầu hoàn do đếm nhầm.
- [ ] Báo cáo ghi rõ số lượt ghé, số lần theo kiện và số liên hệ; một lượt hai kiện không bị hiển thị thành hai lượt ghé.
- [ ] Chỉ kiện có tên trong danh sách tham gia và hồ sơ được công nhận mới tăng bộ đếm đúng một lần.
- [ ] Điều kiện điểm giao hoặc điểm tiếp cận, bước giao, quyền thực hiện và bằng chứng đã có quy tắc được chủ quy trình chấp nhận.
- [ ] Hồ sơ thiếu bằng chứng hoặc xung đột bàn giao có trạng thái chờ, lý do và người xử lý; không tự tác động ngưỡng dừng giao.
- [ ] Gửi lại cùng sự kiện cùng nội dung không tăng đếm hoặc tạo việc trùng; cùng mã khác nội dung không ghi đè im lặng.
- [ ] Dữ liệu ngoại tuyến lưu cả thời gian phát sinh và tiếp nhận; liên hệ cũ đồng bộ muộn không làm lùi kiện đã có POD hợp lệ.
- [ ] Giao một phần lưu kết quả và POD theo kiện; kiện chưa mang đi không thừa hưởng kết quả của kiện đã giao.
- [ ] Kết quả chưa giao chỉ rõ ai giữ hàng; chuyển trách nhiệm về kho đòi hỏi xác nhận bàn giao, không chỉ đổi nhãn.
- [ ] COD đã thu, phải bàn giao và đã bàn giao được đối chiếu riêng; thiếu tiền không xóa lần giao hay tự cộng vào kiện chưa giao.
- [ ] Điều chỉnh có bản ghi gốc, lý do và quyền duyệt; tính lại bộ đếm và đánh giá lại đề xuất hoàn, phí hoặc thông báo bị ảnh hưởng.
- [ ] Bằng chứng chỉ gồm dữ liệu cần thiết được phép; vai trò được xem và thời gian lưu đã được xác định, không bắt buộc thu thông tin đời tư không cần thiết.

## Kết luận

Liên hệ là hoạt động giao tiếp; lần giao là hoạt động giao nhận thực tế được xác định theo chính sách và bằng chứng. Hai loại sự kiện có thể gắn với nhau nhưng không thay thế nhau.

Một mô hình nghiệp vụ tốt giữ riêng nhật ký liên hệ, hồ sơ lần giao, kết quả theo kiện và trách nhiệm giữ hàng, rồi nối chúng bằng các mã tham chiếu rõ ràng. Nhờ đó, quét trùng không tăng sai số lần, đồng bộ muộn không đảo ngược kết quả đã xác nhận, giao một phần không che mất kiện còn lại và sai lệch COD được xử lý đúng ở dòng tiền thay vì bóp méo lịch sử giao nhận.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ cách phân biệt trạng thái, lượt thực hiện và dữ kiện truy vết. Bộ tiêu chí công nhận, phân bổ COD và cách tính ngưỡng trong bài là thiết kế minh họa; không suy ra các hãng áp dụng chung một chính sách.

1. [UPS — Understanding Tracking Status](https://www.ups.com/vn/en/support/tracking-support/where-is-my-package/understanding-tracking-status): Tra cứu ý nghĩa các trạng thái hành trình, đang giao và đã giao để tránh coi mọi cập nhật theo dõi là một lần giao tại địa chỉ.
2. [UPS — Delivery Notice](https://www.ups.com/us/en/support/tracking-support/where-is-my-package/how-to-use-infonotice): Tra cứu thông báo liên quan lượt giao không hoàn tất và hướng xử lý tiếp theo; đối chiếu dấu vết lượt đến giao với một hoạt động liên hệ từ xa.
3. [GS1 — EPCIS, What is Electronic Product Code Information Services?](https://support.gs1.org/support/solutions/articles/43000755325-what-is-electronic-product-code-information-services-epcis-): Tra cứu các chiều dữ kiện sự kiện về đối tượng, thời gian, địa điểm và bối cảnh nghiệp vụ để xác định dữ liệu tối thiểu của hồ sơ lần giao.
