# Liên kết hành trình trực tuyến với quy trình ngoài sản phẩm

> **Trọng tâm bài học:** nối các điểm chạm số với công việc của nhân viên, hệ thống và đối tác để người dùng đạt kết quả ngoài đời. **Nguyên tắc cốt lõi:** mỗi bàn giao phải có người theo dõi, bằng chứng tiếp nhận, hạn phản hồi và cách phục hồi; không coi thao tác thành công trên ứng dụng là dịch vụ đã hoàn tất.

## Mục tiêu học tập

- Xác định điểm đầu, điểm cuối và đơn vị theo dõi của một hành trình xuyên kênh theo kết quả người dùng.
- Phân biệt thành công thao tác, tiếp nhận trách nhiệm và hoàn tất kết quả bằng bằng chứng cụ thể.
- Lập bản đồ liên kết điểm chạm trực tuyến với hoạt động vận hành và thiết kế thỏa thuận bàn giao.
- Thiết kế quy tắc trạng thái, đổi lịch, xử lý trùng và phục hồi khi đối tác không nhận việc.
- Tính chỉ số kết quả, chỉ số bàn giao và chỉ số bảo vệ để kiểm chứng một cải tiến giới hạn.

Một người mua bàn làm việc trên ứng dụng không chỉ muốn nhận thông báo “Đặt hàng thành công”. Họ muốn chiếc bàn được giao đến đúng nơi, lắp đúng và có thể sử dụng. Thanh toán, điều phối kho, vận chuyển, liên hệ với tòa nhà và lắp đặt là những phần khác nhau của cùng một hành trình. Ứng dụng có thể vận hành tốt trong khi trải nghiệm tổng thể vẫn thất bại.

Trong quản lý sản phẩm, liên kết hành trình trực tuyến với quy trình ngoài sản phẩm là làm rõ những phụ thuộc đó, thiết kế cách các bên bàn giao và đo xem người dùng có thực sự đạt kết quả mong muốn hay không. Bài học tập trung vào sản phẩm có dịch vụ hoặc hoạt động tiếp nối ngoài giao diện: thương mại điện tử, giao nhận, đặt lịch, hỗ trợ, triển khai phần mềm và các dịch vụ có nhân viên thực hiện.

## 1. Ranh giới của sản phẩm không phải ranh giới của trải nghiệm

### 1.1. Bắt đầu từ công việc người dùng muốn hoàn thành

Hành trình trực tuyến bao gồm các tương tác qua ứng dụng, website, email, tin nhắn hoặc công cụ số liên quan. Quy trình ngoài sản phẩm bao gồm hoạt động không diễn ra trong sản phẩm đang được thiết kế: nhân viên gọi điện, kho chuẩn bị hàng, đơn vị giao nhận thực hiện, khách hàng xin quyền vào tòa nhà hoặc kế toán đối soát.

“Ngoài sản phẩm” không đồng nghĩa với “không có công nghệ”. Nhân viên điều phối có thể dùng một bảng tính, còn đối tác dùng hệ thống riêng. Cũng không đồng nghĩa với “ngoài doanh nghiệp”: bộ phận vận hành nội bộ vẫn có thể nằm ngoài giao diện mà người dùng nhìn thấy.

Hãy tách ba lớp:

| Lớp | Câu hỏi cần trả lời | Ví dụ với mua bàn kèm lắp đặt |
|---|---|---|
| Kết quả của người dùng | Người dùng muốn thay đổi điều gì trong thực tế? | Có bàn đúng kích thước, được lắp và dùng được |
| Tương tác với sản phẩm | Người dùng làm gì và nhận thông tin gì? | Chọn bàn, đặt khung giờ, thanh toán, theo dõi |
| Quy trình thực hiện | Ai và hệ thống nào tạo ra kết quả đó? | Kho giữ hàng, giao nhận vận chuyển, đội lắp đặt thực hiện |

Nếu chỉ xem lớp thứ hai, nhóm có thể tối ưu tỷ lệ thanh toán thành công nhưng không nhận ra rằng người dùng phải xin nghỉ làm hai lần để chờ thợ.

### 1.2. Phân biệt ba loại “thành công”

- **Thành công thao tác:** biểu mẫu được gửi, giao dịch được ghi nhận hoặc thông báo được phát đi.
- **Thành công thực hiện:** bộ phận tiếp nhận đã nhận việc và thực hiện đúng phần được giao.
- **Thành công theo kết quả:** người dùng đạt mục tiêu đã định trong điều kiện chấp nhận được.

Ba loại này có liên quan nhưng không thay thế nhau. Máy chủ nhận yêu cầu không chứng minh điều phối viên đã nhận việc. Tài xế ghi “đã giao” không chứng minh bàn đã được lắp xong. Khách hàng bấm xác nhận cũng cần được hiểu theo điều họ xác nhận, không được dùng để suy ra mọi khía cạnh chất lượng.

### 1.3. Trách nhiệm của người quản lý sản phẩm

Người quản lý sản phẩm không nhất thiết quản lý kho, tổng đài hay đối tác. Trách nhiệm của họ là làm rõ trải nghiệm cần đạt, phát hiện điểm đứt gãy và phối hợp để có cách giải quyết khả thi.

Điều đó thường đòi hỏi cả thay đổi số lẫn thay đổi vận hành: một trường dữ liệu mới, một quy tắc nhận việc, một khung giờ cam kết thực tế hoặc một cơ chế gọi lại. Đừng mặc định rằng mọi vấn đề đều cần một tính năng mới.

## 2. Xác định phạm vi trước khi vẽ bản đồ

Một bản đồ có ích cần đủ hẹp để ra quyết định nhưng đủ dài để nhìn thấy kết quả thực tế.

### 2.1. Chốt năm yếu tố

1. **Nhóm người dùng và bối cảnh:** ai thực hiện, ở đâu, với giới hạn thời gian hoặc khả năng nào?
2. **Điểm bắt đầu:** sự kiện nào khiến nhu cầu phát sinh hoặc bắt đầu phần hành trình đang nghiên cứu?
3. **Điểm kết thúc:** bằng chứng nào cho thấy nhu cầu đã được giải quyết?
4. **Phạm vi tình huống:** luồng bình thường và những ngoại lệ nào được đưa vào?
5. **Đơn vị theo dõi:** một đơn hàng, một lịch hẹn, một yêu cầu hỗ trợ hay một người dùng?

Ví dụ phạm vi: “Người mua bàn kèm lắp đặt trong khu vực phục vụ, từ khi chọn lịch giao đến khi bàn được lắp và sử dụng được; gồm đổi lịch, giao thiếu linh kiện và không thể vào tòa nhà.” Đây là phạm vi nghiên cứu, không phải cam kết rằng mọi trường hợp ngoại lệ đã được bao phủ.

Nếu một đơn có nhiều kiện hàng hoặc cần nhiều lượt lắp đặt, phải phân biệt mã đơn, mã kiện và mã lịch hẹn. Đo một kiện giao thành công rồi kết luận cả đơn đã hoàn tất sẽ tạo ra số liệu sai.

### 2.2. Ghi rõ điều đã biết và giả định

Bản đồ hiện trạng là mô tả có bằng chứng về điều đang xảy ra. Bản đồ tương lai là thiết kế điều muốn xảy ra. Không trộn hai bản thành một rồi coi quy trình mong muốn đã tồn tại.

Có thể gắn nhãn ngắn cho từng thông tin:

- **Quan sát:** đã thấy trực tiếp qua theo dõi một ca thực hiện.
- **Dữ liệu:** có bản ghi cho nhiều ca, kèm phạm vi và thời điểm.
- **Lời kể:** do người dùng, nhân viên hoặc đối tác mô tả.
- **Giả định:** chưa kiểm chứng, cần xác minh trước khi cam kết.

“Kho luôn chuẩn bị xong trước giờ giao” là một giả định nếu chỉ có trong tài liệu quy trình mà chưa được đối chiếu với ca thực tế.

## 3. Dùng bản đồ hành trình và service blueprint đúng mục đích

Bản đồ hành trình người dùng mô tả người dùng làm gì, mong đợi gì, gặp trở ngại gì qua các giai đoạn. **Service blueprint**, hay bản thiết kế vận hành dịch vụ, bổ sung các hoạt động phía sau để giải thích cách trải nghiệm đó được tạo ra.

Hai góc nhìn nên liên kết với nhau, không thay thế nhau. Không biến bản đồ hành trình thành danh sách tất cả tác vụ của doanh nghiệp; chỉ đưa vào công việc có ảnh hưởng đến kết quả, cam kết hoặc sự gián đoạn cần nghiên cứu.

### 3.1. Các lớp thông tin cần có

| Lớp | Nội dung | Điều dễ bỏ sót |
|---|---|---|
| Mục tiêu và hành động người dùng | Việc người dùng muốn làm tại mỗi giai đoạn | Công việc họ phải tự làm ngoài ứng dụng |
| Điểm chạm nhìn thấy | Màn hình, cuộc gọi, nhân viên, kiện hàng, giấy hẹn | Thông tin mâu thuẫn giữa ứng dụng và nhân viên |
| Hoạt động phía sau | Giữ hàng, phân công, kiểm tra địa chỉ, đối soát | Công việc chờ trong hàng đợi |
| Hệ thống và đối tác | Nơi lưu trạng thái, công cụ nhận việc, đơn vị thực hiện | Không có dữ liệu phản hồi từ đối tác |
| Bàn giao và ngoại lệ | Điều kiện chuyển việc, bên nhận, cách xử lý khi không nhận | “Đã gửi” nhưng không ai chịu trách nhiệm tiếp |
| Bằng chứng và đo lường | Nguồn biết bước đó đã xảy ra | Trạng thái chỉ được cập nhật cuối ngày |

Ranh giới giữa phần nhìn thấy và phần phía sau giúp giải thích một điểm quan trọng: người dùng không thấy hàng đợi của kho nhưng vẫn chịu hậu quả khi nó kéo dài. Không nhìn thấy không có nghĩa là không ảnh hưởng.

### 3.2. Ví dụ bản đồ liên kết rút gọn

Tình huống sau là ví dụ giả định phục vụ học tập, không phải dữ liệu của một doanh nghiệp cụ thể.

| Giai đoạn | Người dùng và điểm chạm số | Công việc ngoài sản phẩm | Bàn giao hoặc bằng chứng cần có |
|---|---|---|---|
| Chọn dịch vụ | Chọn bàn và tùy chọn lắp đặt | Xác định vùng phục vụ, sức chứa lịch, điều kiện vận chuyển | Lịch hiển thị phải dựa trên năng lực có thể cấp |
| Đặt lịch | Gửi địa chỉ, chọn khung giờ | Kiểm tra đường vào, yêu cầu của tòa nhà, đội có thể thực hiện | Phân biệt yêu cầu lịch với lịch được chấp nhận |
| Chuẩn bị | Xem trạng thái chờ | Kho giữ hàng và chuẩn bị đủ linh kiện; điều phối phân công | Có người nhận việc và hạn phản hồi |
| Giao và lắp | Nhận thông tin đến nơi, liên hệ khi cần | Vận chuyển, vào tòa nhà, kiểm tra linh kiện, lắp bàn | Ghi nhận theo từng hoạt động, không đóng đơn quá sớm |
| Hoàn tất | Kiểm tra bàn và nhận hướng dẫn | Xử lý thiếu sót hoặc hẹn lượt bổ sung | Bằng chứng bàn dùng được; có đường báo lỗi |
| Phục hồi | Báo thiếu linh kiện hoặc đổi lịch | Điều phối lại, giao bổ sung, giải quyết chi phí phát sinh | Một hồ sơ liên kết, người phụ trách và lần cập nhật tiếp theo |

Bản đồ này cho thấy một yêu cầu thiết kế không thể giải quyết bằng giao diện đơn thuần: nếu không có dữ liệu năng lực lắp đặt thì việc thêm bộ chọn giờ đẹp hơn không giúp bảo đảm lịch hẹn.

## 4. Thiết kế bàn giao như một thỏa thuận vận hành

Bàn giao là điểm một bên chuyển trách nhiệm hoặc thông tin để bên khác tiếp tục thực hiện. Đây thường là nơi phát sinh lỗi vì mỗi bên hiểu “xong” theo một cách khác nhau.

Ví dụ: ứng dụng coi việc tạo đơn là xong; kho coi việc xuất hàng là xong; đơn vị vận chuyển coi việc đưa kiện đến cửa là xong; khách hàng vẫn chưa có bàn sử dụng được.

### 4.1. Nội dung tối thiểu của một bàn giao

| Thành phần | Cần làm rõ | Ví dụ |
|---|---|---|
| Sự kiện kích hoạt | Khi nào được chuyển việc? | Hàng được giữ và thanh toán ở trạng thái phù hợp |
| Đầu vào cần thiết | Bên nhận cần biết gì để hành động? | Mã đơn, mã lịch hẹn, loại bàn, địa chỉ phục vụ, yêu cầu vào tòa nhà |
| Bên gửi và bên nhận | Ai chuyển và ai có quyền nhận? | Điều phối chuyển cho đội lắp đặt được phân công |
| Điều kiện nhận việc | Khi nào yêu cầu được coi là hợp lệ? | Đủ dữ liệu, trong vùng phục vụ, có năng lực tại khung giờ |
| Xác nhận tiếp nhận | Làm sao biết bên nhận đã nhận trách nhiệm? | Đội được giao việc xác nhận nhận lịch |
| Hạn phản hồi | Bao lâu phải nhận hoặc từ chối? | Theo thời hạn đã thống nhất và có khả năng đáp ứng |
| Điều kiện hoàn tất | Bằng chứng nào đóng được bước? | Lắp xong, kiểm tra kết quả và ghi nhận ngoại lệ còn mở |
| Xử lý thất bại | Ai theo dõi khi không nhận, từ chối hoặc quá hạn? | Điều phối nhận cảnh báo, tìm phương án và cập nhật khách |

Không đưa mọi thông tin vào gói bàn giao chỉ vì có thể. Chỉ chuyển dữ liệu cần cho bên nhận, cho đúng người có quyền truy cập. Ví dụ, đội lắp đặt có thể cần số liên hệ cho ca dịch vụ nhưng không cần lịch sử mua hàng đầy đủ của khách.

### 4.2. Phân biệt ba mức xác nhận

1. **Xác nhận kỹ thuật:** hệ thống đối tác đã nhận thông điệp.
2. **Xác nhận nghiệp vụ:** yêu cầu hợp lệ và một bên đã nhận trách nhiệm thực hiện.
3. **Xác nhận kết quả:** công việc thực tế đạt điều kiện hoàn tất.

Một phản hồi “nhận dữ liệu thành công” không đủ để gửi cho khách nội dung “đội lắp đặt đã xác nhận lịch”. Nội dung hiển thị phải khớp với mức bằng chứng hiện có.

### 4.3. Có người phụ trách cho cả đoạn chờ

Giữa hai bên không được tồn tại một khoảng trống mà ai cũng nghĩ bên kia đang xử lý. Trước khi bên nhận xác nhận, bên gửi hoặc một vai trò điều phối được quy định trước vẫn phải theo dõi yêu cầu.

Với mỗi đoạn chờ, cần trả lời được:

- Yêu cầu đang nằm ở đâu và ai đang chịu trách nhiệm theo dõi?
- Đang chờ điều kiện nào, đến hạn nào?
- Người dùng đã được biết điều gì?
- Nếu điều kiện không đạt, ai quyết định phương án tiếp theo?

Quyền sở hữu ở đây là trách nhiệm bảo đảm tiến triển và thông tin, không nhất thiết là tự mình thực hiện mọi công việc.

## 5. Thiết kế trạng thái theo thực tế, không theo mong muốn

Trạng thái là lời mô tả tình hình mà cả hệ thống, nhân viên và người dùng dựa vào để quyết định. Một trạng thái sai có thể khiến khách xin nghỉ làm không cần thiết hoặc nhân viên bỏ sót việc.

### 5.1. Tách các chiều trạng thái

Đơn hàng có thể đã thanh toán nhưng chưa có lịch lắp; hàng đã giao nhưng chưa lắp xong; lịch được đổi nhưng tiền vẫn đang chờ xử lý. Không nên ép tất cả vào một nhãn “Đang xử lý”.

Tối thiểu hãy phân biệt trạng thái của:

- Đơn hàng hoặc yêu cầu chính.
- Thanh toán, nếu có ảnh hưởng đến việc thực hiện.
- Giao nhận.
- Lịch hẹn và việc lắp đặt.
- Sự cố, hủy và khôi phục dịch vụ.

Người dùng không cần thấy mọi mã nội bộ. Tuy nhiên, lớp trình bày phải được tổng hợp từ những trạng thái có nghĩa rõ ràng, không tạo ra một lời hứa vượt bằng chứng.

Một luồng lịch hẹn có nhánh phục hồi có thể là:

```mermaid
flowchart TD
    A["Đã gửi yêu cầu lịch"] --> B{"Đủ thông tin để bàn giao?"}
    B -->|Chưa| C["Cần bổ sung thông tin"]
    C -->|Khách bổ sung| B
    B -->|Đủ| D["Chờ đội tiếp nhận; điều phối theo dõi"]
    D -->|Đội nhận trách nhiệm| E["Đã được tiếp nhận"]
    E -->|Đủ năng lực và chốt lịch| F["Đã xác nhận khung giờ"]
    F -->|Đội bắt đầu| G["Đang thực hiện"]
    G -->|Đạt điều kiện kết quả| H["Hoàn tất"]
    D -->|Từ chối hoặc quá hạn| I["Điều phối tìm phương án và báo khách"]
    I -->|Khách đồng ý lịch đề xuất| D
    G -->|Thiếu linh kiện| J["Chưa hoàn tất; mở việc bổ sung"]
    J -->|Linh kiện và lịch bổ sung sẵn sàng| D
    F -->|Khách yêu cầu hủy| K["Chờ xác minh khả năng dừng"]
    K -->|Các bên xác nhận dừng| L["Đã hủy; xử lý quyền lợi theo chính sách"]
    K -->|Chưa thể dừng| I
```

Đây là mô hình nghiệp vụ minh họa, không phải bộ trạng thái dùng nguyên xi cho mọi sản phẩm. Từng mũi tên phải có người được phép chuyển trạng thái, điều kiện và nguồn bằng chứng tương ứng. Việc quay lại hàng đợi sau ngoại lệ tạo lần bàn giao mới gắn với yêu cầu cũ, không xóa lịch sử tiếp nhận hoặc lời hứa trước đó.

### 5.2. Quy định nguồn sự thật và độ mới

Nếu ứng dụng, tổng đài và bảng điều phối có thông tin khác nhau, phải quy định nơi quyết định từng loại dữ liệu. Không nhất thiết có một hệ thống quyết định mọi thứ: kho có thể xác nhận tồn hàng, điều phối xác nhận lịch và đơn vị thực hiện xác nhận kết quả tại hiện trường.

Với mỗi thông tin quan trọng, ghi:

- Hệ thống hoặc vai trò chịu trách nhiệm xác nhận.
- Thời điểm sự kiện thực tế xảy ra và thời điểm được ghi nhận.
- Cách phát hiện dữ liệu cũ hoặc cập nhật đến muộn.
- Cách đối soát khi có mâu thuẫn.

Nếu kết quả được nhập vào cuối ngày, sản phẩm không nên quảng bá theo dõi thời gian thực. Có thể hiển thị “Cập nhật gần nhất lúc…” cùng cách liên hệ khi thông tin chưa phản ánh thực tế.

### 5.3. Tránh tác dụng phụ do yêu cầu trùng

Người dùng có thể bấm lại vì mạng yếu, nhân viên có thể gửi lại yêu cầu hoặc đối tác có thể chuyển cùng thông báo nhiều lần. Về mặt sản phẩm, cần thống nhất rằng cùng một yêu cầu không được tạo hai lịch hẹn hoặc hai khoản xử lý độc lập ngoài ý muốn.

Sử dụng mã liên kết ổn định để nhận biết cùng một yêu cầu. Với đội kỹ thuật, làm rõ quy tắc xử lý trùng, cập nhật sai thứ tự và thao tác lại sau lỗi. Một lần thử gửi lại không nên tự biến thành một dịch vụ mới.

## 6. Thiết kế ngoại lệ và phục hồi trước khi mở rộng

Luồng bình thường chỉ cho thấy dịch vụ chạy thế nào khi mọi điều kiện đều thuận lợi. Liên kết hành trình đòi hỏi nhìn cả những lúc người dùng chuyển kênh, mất mạng, không thể có mặt hoặc phát hiện kết quả chưa đạt.

| Ngoại lệ | Nguy cơ với người dùng | Cách nối lại hành trình |
|---|---|---|
| Bên thực hiện không nhận lịch | Khách tin rằng lịch đã chắc chắn và chờ vô ích | Giữ trạng thái chờ đúng nghĩa, có hạn phản hồi và người theo dõi |
| Khách đổi lịch qua điện thoại | Ứng dụng vẫn nhắc lịch cũ | Nhân viên cập nhật vào hồ sơ chung; xác nhận khung giờ mới qua kênh phù hợp |
| Người thực hiện mất kết nối | Hệ thống hiển thị chậm, dễ phát sinh thao tác lặp | Cho phép ghi nhận có kiểm soát và đồng bộ sau; hiển thị độ mới dữ liệu |
| Không thể vào tòa nhà | Mất chuyến giao, khách phải thu xếp lại | Hỏi điều kiện vào từ trước; có đầu mối xử lý ngay khi vướng |
| Thiếu linh kiện | Kiện hàng đã giao nhưng mục tiêu chưa đạt | Không đóng kết quả tổng thể; tạo việc bổ sung gắn với đơn cũ |
| Khách yêu cầu hủy khi hàng đang đi | Một bên hủy, bên khác vẫn thực hiện | Xác định khả năng dừng thực tế, người điều phối và trạng thái chờ xác nhận |
| Đối tác báo hoàn tất nhưng khách phản ánh chưa xong | Tranh chấp trạng thái và quyền lợi | Mở hồ sơ kiểm tra, giữ bằng chứng cần thiết và cho biết lần cập nhật tiếp |

### 6.1. Không bắt người dùng làm cầu nối dữ liệu

Nếu khách phải đọc lại địa chỉ, mô tả sự cố và mã đơn cho mỗi bộ phận, hành trình chưa được liên kết tốt. Mã tham chiếu chung và bản tóm tắt phù hợp có thể giảm việc kể lại.

Tuy nhiên, việc “nhớ khách” không có nghĩa tự động chia sẻ toàn bộ dữ liệu giữa các bên. Cần xác minh người đang yêu cầu thay đổi, cấp quyền theo vai trò và giới hạn dữ liệu được chuyển. Không dùng số điện thoại làm mã công khai để mọi người tra cứu được hồ sơ.

### 6.2. Phục hồi cần lời hứa mới có thể giữ được

Một thông báo xin lỗi không thay thế phương án xử lý. Khi gián đoạn, người dùng thường cần biết:

1. Điều gì đã biết chắc và điều gì còn đang xác minh.
2. Họ có cần làm gì ngay không.
3. Những lựa chọn thực tế: tiếp tục chờ, chọn lịch khác hoặc yêu cầu hủy theo điều kiện đã công bố.
4. Ai phụ trách và khi nào có cập nhật tiếp theo.

Nếu chưa biết thời gian hoàn tất, hãy cam kết thời điểm cập nhật thay vì tự tạo một thời gian đến nơi không có căn cứ. Cơ chế xử lý chi phí hoặc quyền lợi phải khớp chính sách đã thống nhất, không để mỗi nhân viên hứa một kiểu.

## 7. Thu thập bằng chứng xuyên kênh

Chỉ xem dữ liệu trong ứng dụng sẽ bỏ sót những bước người dùng chuyển sang điện thoại, gặp nhân viên hoặc tự tìm cách giải quyết.

### 7.1. Kết hợp các nguồn có thể đối chiếu

- **Phỏng vấn người dùng theo một ca cụ thể:** hỏi lần gần nhất, họ đã làm gì, lúc nào phải đổi kênh, lúc nào không biết nên làm gì tiếp.
- **Quan sát nhân viên thực hiện:** đi theo một ca hoặc xem cách nhận việc để phát hiện thao tác vòng, nhập lại và cách xử lý không có trong tài liệu.
- **Hồ sơ hỗ trợ và lý do liên hệ:** xác định câu hỏi lặp lại như “lịch của tôi đã chắc chưa?” hoặc “đã giao nhưng chưa ai lắp”.
- **Nhật ký sự kiện và hồ sơ vận hành:** nối thời điểm gửi yêu cầu, nhận trách nhiệm, thực hiện và kết quả.
- **Rà soát ca thất bại và ca thành công:** không chỉ chọn những trường hợp đẹp hoặc chỉ nghe những khách chủ động khiếu nại.

Xin phép và tuân theo quy trình thích hợp khi quan sát hoặc ghi lại thông tin cá nhân. Không cần đưa dữ liệu nhận dạng thật vào bản đồ phục vụ thảo luận rộng.

### 7.2. Dùng mã liên kết, không chỉ dùng tên hoặc số điện thoại

Một yêu cầu nên có mã đủ ổn định để nối dữ liệu giữa các kênh. Nếu một đơn có nhiều lịch, giữ quan hệ giữa mã đơn và các mã lịch; đừng coi chúng là cùng một đơn vị.

Ví dụ tập dữ liệu sự kiện tối thiểu:

```text
order_id: mã đơn
appointment_id: mã lịch hẹn
handoff_id: mã lần bàn giao
stage: giai đoạn nghiệp vụ
from_role / to_role: vai trò gửi và nhận
event_type: gửi, nhận, từ chối, hoàn tất hoặc mở ngoại lệ
occurred_at: thời điểm sự kiện xảy ra
recorded_at: thời điểm được ghi vào hệ thống
reason_code: lý do chờ hoặc không hoàn tất
source: hệ thống hoặc kênh ghi nhận
```

Các trường này là gợi ý phân tích, không phải yêu cầu thu thập mọi thứ trong mọi sản phẩm. Địa chỉ chi tiết và số liên hệ nên ở nơi được bảo vệ và chỉ được truy cập khi cần thực hiện dịch vụ, không xuất hiện mặc định trong nhật ký phân tích dùng chung.

### 7.3. Tìm độ lệch thay vì chỉ tìm lỗi giao diện

Đối chiếu lời hứa, hiểu biết của người dùng và thực tế:

| Câu hỏi | Dấu hiệu đứt gãy |
|---|---|
| Người dùng nghĩ bước nào đã hoàn tất? | Khách hiểu “yêu cầu đã gửi” là “lịch chắc chắn” |
| Bộ phận sau có đủ thông tin để tiếp tục không? | Có đơn nhưng thiếu điều kiện vào tòa nhà |
| Bên nhận có thật sự nhận việc không? | Thông điệp đến hệ thống nhưng chưa được phân công |
| Các kênh có cùng phiên bản lịch không? | Tổng đài đổi lịch nhưng thông báo tự động vẫn nhắc lịch cũ |
| Kết quả được ghi nhận có phản ánh thực tế không? | Giao hàng được tính là hoàn tất dù còn chờ lắp |

Khi chưa tìm ra nguyên nhân, giữ mô tả ở mức quan sát: “khách không nhận được xác nhận trước ngày hẹn”, chưa kết luận ngay rằng “cần thêm thông báo đẩy”.

## 8. Chuyển vấn đề thành quyết định sản phẩm và vận hành

### 8.1. Viết vấn đề theo kết quả bị cản trở

Mẫu hữu ích:

> Với [nhóm người dùng/bối cảnh], tại [điểm bàn giao], [điều quan sát được] khiến họ không thể [kết quả], thể hiện qua [bằng chứng]. Chúng ta chưa biết chắc [giả định cần kiểm chứng].

Ví dụ giả định:

> Với người mua bàn kèm lắp đặt cần có mặt tại nhà, bước từ gửi yêu cầu đến xác nhận lịch không cho biết đội nào đã nhận việc. Khách phải gọi hỏi và không biết có nên thu xếp nghỉ làm. Cần kiểm tra tỷ lệ yêu cầu chưa được tiếp nhận và cách khách hiểu thông báo hiện tại trước khi chọn giải pháp.

Cách viết này mở ra nhiều hướng: sửa ngôn ngữ, thêm xác nhận nghiệp vụ, thay quy tắc phân công hoặc giới hạn khung giờ được bán. Nó không khóa nhóm vào một tính năng ngay từ đầu.

### 8.2. So sánh giải pháp trên toàn hành trình

| Phương án | Giá trị có thể tạo | Điều phải kiểm chứng |
|---|---|---|
| Sửa nội dung trạng thái chờ | Giảm hiểu nhầm và kỳ vọng sai | Người dùng có hiểu và biết bước tiếp theo không? |
| Tạo hàng đợi chung và người nhận việc | Giảm yêu cầu bị bỏ quên | Đội vận hành có theo dõi được và có năng lực xử lý không? |
| Kết nối trạng thái với đối tác | Giảm cập nhật chậm và nhập lại | Dữ liệu của đối tác có phản ánh việc nhận trách nhiệm thực tế không? |
| Chỉ mở lịch phù hợp năng lực | Giảm cam kết vượt khả năng | Năng lực có được cập nhật đủ thường xuyên không? |
| Tăng thông báo nhắc khách | Có thể giảm quên lịch | Lịch đã được xác nhận thật chưa, hay chỉ khiến lời hứa sai lặp lại nhiều lần? |

Ưu tiên không chỉ theo số người bị ảnh hưởng. Cần xét mức tổn hại, tần suất, độ tin cậy của bằng chứng, giá trị khi sửa và chi phí thay đổi. Một ngoại lệ ít gặp nhưng khiến người dùng chịu chi phí lớn có thể đáng xử lý trước một bất tiện phổ biến nhưng nhẹ.

Không dùng điểm ưu tiên để che giấu ràng buộc bắt buộc. Những yêu cầu về quyền truy cập, tính trung thực của cam kết hoặc khả năng xử lý sự cố cần được giải quyết ở mức thích hợp trước khi mở rộng.

### 8.3. Tách điều kiện cần ra khỏi tính năng đến sau

Một lộ trình có thể gồm:

- Trước hết thống nhất nghĩa trạng thái, người phụ trách và cách tiếp nhận.
- Sau đó thử quy trình với hàng đợi có kiểm soát, đo thời gian chờ và lỗi bỏ sót.
- Chỉ tự động hóa khi biết rõ dữ liệu nào đáng tin và ngoại lệ nào cần người quyết định.
- Mở rộng vùng phục vụ hoặc số đối tác sau khi cả năng lực thực hiện lẫn khả năng phục hồi đã được kiểm chứng.

Thử thủ công có thể phù hợp ở quy mô nhỏ nhưng phải ghi nhận được trách nhiệm, tránh thất lạc thông tin và tính đủ công sức nhân viên. Một phép thử dựa vào việc một người âm thầm cứu mọi ca không chứng minh quy trình có thể mở rộng.

## 9. Đo cả kết quả cuối và chất lượng bàn giao

### 9.1. Chọn thước đo theo câu hỏi

| Câu hỏi | Chỉ số gợi ý | Lưu ý định nghĩa |
|---|---|---|
| Người dùng có đạt mục tiêu không? | Tỷ lệ đơn có bàn lắp xong và dùng được trong cửa sổ quan sát | Không dùng “đã thanh toán” hoặc “đã giao kiện” làm thay thế |
| Lời hứa về lịch có được giữ không? | Tỷ lệ hoàn tất trong khung giờ đã cam kết | Lưu lịch gốc, lý do và bên đề nghị đổi lịch |
| Bàn giao có bị rơi không? | Tỷ lệ yêu cầu không được tiếp nhận trong hạn | Chốt mốc bắt đầu, thời hạn và bên có trách nhiệm |
| Khách có phải tự nối các bên không? | Tỷ lệ đơn phát sinh liên hệ để hỏi tiến độ hoặc lặp thông tin | Phân loại đúng lý do; không gộp mọi cuộc gọi thành vấn đề |
| Quá trình tốn bao lâu? | Thời gian từ gửi yêu cầu đến tiếp nhận; từ xác nhận đến kết quả | Phân biệt thời gian thực tế với giờ làm việc dùng trong quy ước |
| Giải pháp có đẩy chi phí sang nơi khác không? | Số lượt đi lại, công điều phối, làm thêm giờ, phản ánh chất lượng | Dùng làm chỉ số bảo vệ, không chỉ nhìn tỷ lệ chuyển đổi |

Với thời gian chờ, nên nhìn phân bố như trung vị và các mốc phần trăm cao, không chỉ nhìn trung bình. Đồng thời báo số ca còn mở và tuổi của chúng; chỉ đo trên ca đã xong có thể bỏ mất chính các ca bị kẹt lâu nhất.

### 9.2. Ví dụ tính chỉ số với dữ liệu giả định

Giả sử có **100 đơn đủ điều kiện đã có lịch lắp trong một tuần**. Mỗi đơn trong ví dụ chỉ có một lịch đầu tiên. Nhóm quan sát đến hết bảy ngày sau ngày hẹn đầu tiên của từng đơn và có dữ liệu đầy đủ cho cả nhóm:

- 90 đơn được bên thực hiện tiếp nhận trong thời hạn đã thống nhất.
- 86 đơn hoàn tất ngay trong khung giờ hẹn đầu tiên.
- 9 đơn hoàn tất muộn hơn nhưng vẫn trong cửa sổ quan sát.
- 5 đơn còn chưa hoàn tất khi hết cửa sổ quan sát.

Khi đó:

```text
Tỷ lệ tiếp nhận đúng hạn = 90 / 100 = 90%
Tỷ lệ chưa được tiếp nhận đúng hạn = 10 / 100 = 10%
Tỷ lệ hoàn tất trong khung giờ đầu tiên = 86 / 100 = 86%
Tỷ lệ hoàn tất trong cửa sổ quan sát = (86 + 9) / 100 = 95%
Tỷ lệ còn chưa hoàn tất cuối cửa sổ = 5 / 100 = 5%
```

95% hoàn tất cuối cùng không có nghĩa 95% đúng hẹn. Cũng không thể suy ra rằng 10 đơn tiếp nhận trễ chính là 9 đơn hoàn tất muộn và 1 đơn còn mở, vì dữ liệu trên chưa cho biết giao của các nhóm đó. Muốn giải thích nguyên nhân cần đối chiếu theo từng mã đơn.

Những đơn đã hủy, thiếu dữ liệu hoặc không đủ điều kiện phải có quy tắc xử lý nhất quán và được báo riêng. Không âm thầm xóa ca khó khỏi mẫu. Nếu có đổi lịch do khách yêu cầu, phân loại riêng với đổi lịch do doanh nghiệp không đáp ứng; vẫn giữ lịch sử lời hứa để tránh cải thiện chỉ số bằng cách dời mốc liên tục.

### 9.3. Không biến chỉ số thành động cơ sai

Nếu thưởng cho “đóng đơn nhanh”, nhân viên có thể đóng trước khi lắp xong. Nếu chỉ đo thời gian tiếp nhận, đội có thể bấm nhận rồi để yêu cầu nằm im. Kết hợp chỉ số trung gian với kết quả cuối và kiểm tra mẫu thực tế để phát hiện những lệch lạc này.

Tương tự, giảm cuộc gọi hỗ trợ chỉ có giá trị khi khách ít cần gọi, không phải vì số điện thoại bị giấu hoặc họ không liên hệ được.

## 10. Kiểm chứng và ra mắt theo khả năng thực hiện

### 10.1. Chuyển thiết kế thành tiêu chí chấp nhận

Tiêu chí chấp nhận cần kiểm tra được trên một ca xuyên suốt, không dừng ở màn hình:

- Khi khách gửi yêu cầu, họ biết lịch còn chờ hay đã chắc chắn và biết thời điểm sẽ có phản hồi.
- Khi bên nhận từ chối hoặc không nhận trong hạn, có người phụ trách xử lý và khách không bị giữ ở trạng thái im lặng vô thời hạn.
- Khi đổi lịch qua một kênh, các kênh đang sử dụng có cách cập nhật hoặc xử lý chênh lệch rõ ràng.
- Khi thông tin tới trễ hoặc bị gửi lại, không tạo lịch trùng và không đưa trạng thái đã hoàn tất về trạng thái cũ một cách vô lý.
- Khi đã giao nhưng chưa lắp, kết quả tổng thể vẫn chưa được đóng như hoàn tất.
- Khi xảy ra ngoại lệ, hồ sơ tiếp tục liên kết với yêu cầu cũ và người dùng biết bước tiếp theo.

Không chỉ hỏi “màn hình có hiển thị đúng không?”. Hãy hỏi “nhân viên có nhận được việc, có đủ thông tin, có quyền và có thời gian để làm không?”.

### 10.2. Diễn tập ca liên phòng ban

Trước khi mở rộng, đưa người dùng hoặc người đóng vai khách, hỗ trợ, điều phối và đối tác qua một số ca:

1. Một ca bình thường từ đặt lịch đến bàn dùng được.
2. Một ca không có đội nhận việc trước hạn.
3. Một ca khách đổi lịch qua điện thoại trong khi thông báo cũ đã được lên lịch gửi.
4. Một ca giao thiếu linh kiện, cần lượt lắp bổ sung.
5. Một ca người thực hiện cập nhật muộn hoặc gửi cùng kết quả hai lần.

Quan sát chỗ phải đoán, nhập lại hoặc hỏi miệng. Ghi ai đưa ra quyết định và thông tin nào khách nhận. Một cuộc họp mà mọi người đều đồng ý với sơ đồ chưa phải bằng chứng quy trình hoạt động.

### 10.3. Thử nghiệm giới hạn và điều kiện mở rộng

Có thể thử ở một vùng, một loại bàn hoặc một nhóm thực hiện trước. Chốt trước phạm vi, thời gian, chỉ số, cách hỗ trợ và điều kiện tạm dừng. Ngưỡng phải được chọn từ mức phục vụ mong muốn và năng lực thực tế, không lấy tùy tiện từ ví dụ trong bài.

Nếu so sánh trước và sau, xem xét thay đổi về lượng đơn, địa bàn, loại hàng, ngày làm việc và nhân sự. Một tuần ít đơn hơn có thể làm đúng hẹn tăng dù quy trình không tốt lên. Khi chưa loại được yếu tố khác, mô tả kết quả là tín hiệu cần kiểm chứng thêm thay vì khẳng định quan hệ nhân quả.

Ra mắt không chỉ là phát hành ứng dụng. Cần hướng dẫn nhân viên, thống nhất với đối tác, có người theo dõi hàng đợi, chuẩn bị xử lý ca tồn và biết khi nào phải giảm nhận lịch. Dừng mở thêm lịch không có nghĩa bỏ các đơn đang chờ; phải có kế hoạch hoàn tất hoặc phục hồi cho họ.

## Sản phẩm mẫu: quy tắc bàn giao cho dịch vụ giao và lắp bàn

### Bối cảnh và kịch bản đầu-cuối

Đây là thiết kế giả định để diễn tập, không phải cam kết thời gian hay kết quả của doanh nghiệp thật. Cửa hàng thử tại một khu vực với một điều phối viên phụ trách và một đội lắp đặt. Giờ nhận việc là 08:00–17:00 từ thứ Hai đến thứ Sáu, không có ngày nghỉ trong ca minh họa. Hạn đội nhận hoặc từ chối là **30 phút làm việc tính từ lúc hồ sơ đủ điều kiện được gửi**; thời gian ngoài giờ không được tính. Ví dụ gửi lúc 16:50 thứ Hai thì hạn là 08:20 thứ Ba. Nếu giờ hẹn đề xuất đến trước khi hết hạn phản hồi, điều phối không mở lịch đó cho khách chọn.

Đầu vào của ca bình thường: đơn `O-71` đã đủ điều kiện thanh toán và giữ hàng, lịch `A-71` đề xuất thứ Ba 14:00–16:00, đủ linh kiện, trong vùng phục vụ; khách đã xác nhận được dùng thang hàng trong khung giờ đó. Địa chỉ và liên hệ nằm trong hồ sơ tác nghiệp được phân quyền, không đưa vào bảng phân tích dùng chung.

| Mốc của ca giả định | Thao tác số và công việc thực tế | Bằng chứng, trách nhiệm và điều khách thấy |
|---|---|---|
| Thứ Hai 09:00 | Khách gửi yêu cầu; điều phối kiểm tra điều kiện và gửi bàn giao `H-71` | Hồ sơ ghi hạn 09:30, người theo dõi là điều phối; khách thấy “Đang chờ xác nhận, có phản hồi trước 09:30” |
| 09:20 | Đội nhận `H-71` sau khi kiểm tra đủ thông tin | Ghi đội nhận và thời điểm nhận; mới là tiếp nhận, chưa tự gửi thông báo chắc chắn về giờ |
| 09:25 | Điều phối đối chiếu hàng giữ, tuyến giao và lịch đội; chốt `A-71` | Lưu phiên bản lịch 1; ứng dụng và tổng đài cùng đọc khung giờ thứ Ba 14:00–16:00 đã được xác nhận |
| Thứ Ba 14:10 | Đơn vị giao nhận giao đủ kiện, đội lắp bắt đầu | Giao nhận là “Đã giao”, lắp đặt là “Đang thực hiện”; kết quả tổng thể chưa hoàn tất |
| 14:45 | Đội hoàn thành lắp, kiểm tra độ ổn định và ghi kết quả | Có bằng chứng kiểm tra nhưng còn chờ đối chiếu kết quả với khách |
| 14:55 | Khách kiểm tra bàn dùng được, điều phối thấy không còn sự cố mở | Ghi kết quả “Hoàn tất”, giữ lịch sử bàn giao và hướng dẫn báo thiếu sót sau dịch vụ |

### Đầu ra hoàn chỉnh: bảng quy tắc và tiêu chí chấp nhận

Bảng sau là thỏa thuận vận hành của phép thử. Mỗi dòng dùng dạng **Cho trước – Khi – Thì** để có thể kiểm tra xuyên kênh, không chỉ kiểm tra giao diện.

| Mã | Cho trước | Khi | Thì: hành vi và bằng chứng bắt buộc |
|---|---|---|---|
| AC-01 | Đơn đủ điều kiện, khung giờ nằm trong năng lực dự kiến và dữ liệu vào tòa nhà đầy đủ | Điều phối gửi yêu cầu cho đội | Tạo mã bàn giao, ghi người theo dõi và hạn 30 phút làm việc; hiển thị “Đang chờ xác nhận”, không gọi đó là lịch chắc chắn |
| AC-02 | Có mã bàn giao đang chờ | Hệ thống đối tác báo đã nhận thông điệp nhưng đội chưa nhận việc | Chỉ ghi nhận kỹ thuật; điều phối vẫn sở hữu đoạn chờ, trạng thái nghiệp vụ không đổi |
| AC-03 | Đội đã nhận trách nhiệm đúng lịch; hàng giữ và tuyến giao được xác nhận | Điều phối chốt khung giờ | Lưu phiên bản lịch hiện hành, người chốt và thời điểm; chỉ lúc này mới báo lịch đã xác nhận qua kênh khách sử dụng |
| AC-04 | Bàn giao chưa được nhận | Đội từ chối hoặc hết hạn phản hồi | Đưa vào hàng đợi ngoại lệ của điều phối, ghi lý do và báo khách chưa có lịch chắc chắn; điều phối phải cập nhật phương án hoặc tiến độ trong 30 phút làm việc tiếp theo |
| AC-05 | Đã có lịch và khách đã được xác minh qua quy trình hỗ trợ | Khách gọi xin đổi lịch | Lưu đề xuất mới trong cùng đơn, chưa coi là lịch đã xác nhận; tạm dừng nhắc tự động cho lịch cũ, điều phối xác minh khả năng dừng với đội và chốt lại phiên bản với các bên; nếu chưa dừng được phải báo rõ cho khách |
| AC-06 | Hàng đã giao nhưng lắp chưa đạt | Đội báo thiếu linh kiện hoặc khách báo bàn chưa dùng được | Giữ kết quả tổng thể chưa hoàn tất, mở việc bổ sung gắn với đơn cũ, điều phối theo dõi và thông báo thời điểm cập nhật tiếp; không tự hứa ngày lắp mới khi chưa có năng lực |
| AC-07 | Hồ sơ đã có sự kiện nhận hoặc kết quả hoàn tất | Nhận lại cùng sự kiện, hoặc nhận cập nhật cũ hơn phiên bản hiện hành | Không tạo lịch, chuyến đi hoặc kết quả hoàn tất thứ hai; lưu dấu đối soát, không cho bản cũ ghi đè lịch mới hoặc hạ trạng thái hoàn tất |
| AC-08 | Có bằng chứng đã giao đủ, lắp đạt kiểm tra, khách xác nhận dùng được và không còn sự cố cần xử lý | Điều phối kết thúc ca | Ghi hoàn tất theo mã đơn; nếu khách chưa xác nhận hoặc có phản ánh mâu thuẫn thì giữ chờ xác minh với người theo dõi, không suy diễn im lặng là đồng ý |

Nhánh ngoại lệ của chính ca này: nếu thứ Ba 14:10 phát hiện thiếu bộ ốc, AC-06 được kích hoạt thay cho bước lắp hoàn tất. Đội ghi lý do và mở việc `L-72` liên kết `O-71`; điều phối hẹn cập nhật lúc 14:40 cùng ngày, không hẹn lắp lại khi kho chưa có linh kiện. Giả sử lúc 14:30 kho xác nhận linh kiện đã đủ và đội có chỗ thứ Tư 09:00–10:00, điều phối xin khách chấp nhận rồi tạo lịch bổ sung `A-72`, bàn giao `H-72` và xác nhận theo AC-01 đến AC-03. Thứ Tư 09:40 lắp đạt, 09:50 khách xác nhận dùng được và việc thiếu linh kiện được đóng thì `O-71` mới hoàn tất. Lịch đầu vẫn ghi không đạt kết quả, lịch bổ sung không được dùng để viết lại lịch sử đúng hẹn.

### Vì sao chọn thiết kế này?

1. **Tách tiếp nhận khỏi xác nhận lịch:** một đội bấm nhận việc chưa chứng minh kho và tuyến giao đều sẵn sàng. AC-03 yêu cầu đối chiếu các phụ thuộc trước khi khách thu xếp thời gian chờ.
2. **Giữ người theo dõi trong đoạn chờ:** AC-02 và AC-04 không chuyển trách nhiệm cho một hệ thống vừa nhận thông điệp. Hạn tiếp theo buộc điều phối thông tin cho khách ngay cả khi chưa có giải pháp cuối cùng.
3. **Giữ mã đơn, tách lần thực hiện:** `A-72` và `H-72` cho thấy lần bổ sung mà không nhân đôi đơn hoặc che việc lỡ lịch. Cấu trúc này giúp tính cả kết quả cuối và độ tin cậy của lời hứa đầu.
4. **Một phiên bản lịch được kiểm soát trên nhiều kênh:** AC-05 giảm nhắc sai giờ, nhưng vẫn kiểm tra người thực hiện đã dừng được chưa. Một cuộc gọi không được tự biến thành xác nhận năng lực chưa tồn tại.

Trước khi mở rộng, diễn tập đủ tám tiêu chí với ứng dụng, tổng đài và đội thực hiện; kiểm tra cả hàng đợi còn mở. Phép thử chỉ cho thấy thiết kế có thể vận hành trong phạm vi giả định này, chưa chứng minh các hạn phản hồi thích hợp cho mọi quy mô.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đổi “đã gửi yêu cầu” thành “đã xác nhận lịch” ngay sau thanh toán | Đồng nhất thành công kỹ thuật với nhận trách nhiệm; khách chuẩn bị theo lời hứa chưa có người thực hiện | Sai: nhận thông điệp → xác nhận lịch. Đúng: giữ trạng thái chờ, yêu cầu bằng chứng đội nhận và các phụ thuộc sẵn sàng rồi mới xác nhận |
| Vẽ hành trình kết thúc ở lúc kiện đến cửa | Ranh giới theo bộ phận giao hàng làm mất phần lắp; chỉ số đẹp dù khách chưa có bàn dùng được | Viết tiêu chí kết thúc là bàn đã lắp đạt và dùng được; tách giao nhận, lắp đặt, kết quả tổng thể khi đo |
| Gửi danh sách cho đối tác rồi bỏ khỏi hàng đợi của mình | Không có xác nhận nghiệp vụ nên không ai theo dõi ca chưa được nhận | Gắn mã bàn giao, người phụ trách và hạn; bên gửi giữ trách nhiệm đến khi bên nhận xác nhận; hết hạn phải vào hàng đợi ngoại lệ |
| Tổng đài đổi lịch trong ghi chú riêng nhưng ứng dụng tiếp tục nhắc giờ cũ | Hai nguồn lịch cạnh tranh; đội và khách hành động theo thông tin khác nhau | Lưu đề xuất và phiên bản lịch trong hồ sơ chung, chốt lại với đội; hủy hoặc vô hiệu nhắc cũ, đối soát các kênh chưa cập nhật |
| Đối tác gửi lại cập nhật làm phát sinh hai chuyến lắp | Không phân biệt một lần gửi lại với một yêu cầu dịch vụ mới; tăng chi phí và gây rối cho khách | Dùng mã sự kiện và mã lịch ổn định để nhận biết bản lặp; chỉ tạo lịch bổ sung qua quy tắc nghiệp vụ rõ ràng, có liên kết với đơn cũ |
| Báo “95% hoàn tất” như “95% đúng hẹn” và bỏ ca còn mở | Định nghĩa chỉ số mơ hồ che thời gian chờ và biến đóng hồ sơ thành mục tiêu | Chốt nhóm đơn và cửa sổ quan sát; báo riêng đúng lịch đầu, hoàn tất muộn, chưa xong và tuổi ca mở; đối chiếu kết quả thực tế theo mã đơn |

## Bài thực hành

Các tình huống dưới đây độc lập và dùng dữ liệu giả định; không cộng dồn mẫu số giữa các bài.

### Bài 1. Phân loại bằng chứng và trạng thái

Ba hồ sơ có thông tin sau: `B-01` đã thanh toán, hệ thống đối tác báo nhận thông điệp nhưng chưa có đội nhận; `B-02` đã có đội nhận nhưng kho chưa xác nhận đủ linh kiện và tuyến giao chưa chốt; `B-03` đã giao và lắp, kiểm tra đạt, khách xác nhận dùng được, không còn sự cố mở. Sản phẩm hiện hiển thị cả ba là “Hoàn tất”.

**Đầu ra:** lập bảng ba dòng gồm mức bằng chứng đang có, trạng thái phù hợp để báo khách và điều kiện còn thiếu trước khi hoàn tất. Nêu một hậu quả của trạng thái hiện tại.

### Bài 2. Đổi lịch sát giờ qua tổng đài

Lịch `C-12` đã xác nhận 14:00–16:00; lúc 13:40 khách gọi xin chuyển sang sáng mai. Đội đang trên đường, chưa trả lời việc dừng chuyến; chưa kiểm tra được năng lực ngày mai. Một thông báo nhắc lịch cũ dự kiến gửi lúc 13:45. Trong tình huống này, quy trình nội bộ yêu cầu điều phối cập nhật tiến độ cho khách trước 14:00 dù chưa có quyết định cuối.

**Đầu ra:** viết bốn bước xử lý có người phụ trách, cách xử lý thông báo 13:45 và một thông điệp cho khách. Phân biệt đề xuất mới với lịch đã xác nhận; không tự hứa đội dừng được hay có chỗ sáng mai.

### Bài 3. Tính chỉ số mà không che ca chưa xong

Một nhóm **50 đơn đủ điều kiện**, mỗi đơn có một lịch đầu và được quan sát đủ bảy ngày sau lịch đầu: 42 được đội tiếp nhận trong hạn; 35 hoàn tất trong khung giờ đầu; 10 hoàn tất muộn trong cửa sổ quan sát; 5 còn mở. Ba nhóm kết quả sau cùng không giao nhau. Tổng công điều phối cho cả nhóm là 600 phút. Không có dữ liệu giao giữa nhóm tiếp nhận đúng hạn và các nhóm kết quả.

**Đầu ra:** tính tỷ lệ tiếp nhận đúng hạn, hoàn tất đúng khung giờ đầu, hoàn tất trong cửa sổ, còn mở và số phút điều phối trên mỗi đơn. Viết một kết luận được phép rút ra và một kết luận không thể rút ra về nguyên nhân.

### Bài 4. Tìm điểm đứt gãy và thiết kế thử nghiệm tổng hợp

Một cửa hàng giả định bán bàn làm việc kèm giao hàng và lắp đặt. Hiện trạng được mô tả như sau:

- Khi khách chọn giờ và thanh toán, ứng dụng ngay lập tức hiển thị “Lịch lắp đặt đã được xác nhận”.
- Nhân viên điều phối xuất danh sách đơn vào cuối ngày rồi gửi cho đội lắp đặt.
- Đội lắp đặt tự chọn ca có thể thực hiện; không có bước ghi nhận đã nhận hoặc từ chối từng ca trên hồ sơ chung.
- Nếu khách gọi đổi lịch, tổng đài ghi chú riêng. Danh sách đội lắp đặt nhận không tự được thay đổi.
- Khi đơn vị vận chuyển đánh dấu đã giao hàng, ứng dụng đóng đơn là “Hoàn tất”, kể cả khi đội lắp đặt chưa đến.
- Khách sống tại một số tòa nhà phải tự xin giờ sử dụng thang hàng; biểu mẫu hiện không hỏi điều kiện này.

Hãy thực hiện:

1. Xác định kết quả thật của người dùng và ranh giới hành trình cần nghiên cứu.
2. Nêu ít nhất bốn điểm đứt gãy, phân biệt quan sát với nguyên nhân còn cần kiểm chứng.
3. Thiết kế bàn giao từ điều phối sang đội lắp đặt, gồm trách nhiệm, xác nhận, thời hạn và ngoại lệ.
4. Đề xuất một gói cải tiến nhỏ có thể thử trước, chưa cần kết nối tự động mọi đối tác.
5. Chọn một chỉ số kết quả, hai chỉ số bàn giao và một chỉ số bảo vệ. Viết rõ đơn vị đo và nguồn dữ liệu cần có.

Không có đủ dữ liệu để kết luận tần suất lỗi, ước tính lợi nhuận hay chọn một ngưỡng thời gian phù hợp cho cửa hàng này. Hãy ghi những điều cần thu thập thay vì tự bịa số liệu.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

### Đáp án Bài 1. Phân loại bằng chứng và trạng thái

| Hồ sơ | Bằng chứng đang có | Trạng thái phù hợp để báo khách | Điều kiện còn thiếu trước khi hoàn tất |
|---|---|---|---|
| `B-01` | Thanh toán và xác nhận kỹ thuật của hệ thống đối tác | “Đang chờ đội tiếp nhận; lịch chưa được xác nhận” | Đội nhận trách nhiệm, hàng và tuyến giao sẵn sàng, lịch được chốt; sau đó còn phải giao, lắp đạt và xác minh kết quả |
| `B-02` | Đội đã nhận trách nhiệm, nhưng chưa đủ bằng chứng về các phụ thuộc | “Đã tiếp nhận; đang kiểm tra để xác nhận khung giờ” | Kho xác nhận đủ linh kiện, tuyến giao và lịch được chốt; sau đó hoàn thành dịch vụ và xác minh kết quả |
| `B-03` | Đã giao, lắp đạt, khách xác nhận dùng được và không còn sự cố mở | “Hoàn tất” | Không thiếu điều kiện nào theo dữ kiện đã cho; vẫn giữ lịch sử và đường báo thiếu sót sau dịch vụ |

`B-01` mới xác nhận việc truyền thông tin; `B-02` xác nhận trách nhiệm, không chứng minh đủ năng lực thực hiện; chỉ `B-03` đạt kết quả. Hiển thị “Hoàn tất” cho hai hồ sơ đầu có thể khiến khách tưởng dịch vụ đã xong và nhân viên bỏ ca khỏi hàng đợi trong khi vẫn còn việc cần làm.

### Đáp án Bài 2. Đổi lịch sát giờ qua tổng đài

1. **Tổng đài:** xác minh khách theo quy trình hỗ trợ, ghi yêu cầu lúc 13:40 vào hồ sơ `C-12`; lưu sáng mai là đề xuất, giữ lịch sử lịch 14:00–16:00 và chuyển ngay cho điều phối phụ trách.
2. **Điều phối phối hợp người quản lý thông báo:** tạm dừng nhắc lịch cũ lúc 13:45, kiểm tra kết quả dừng và ghi bằng chứng. Nếu thông báo đã gửi hoặc chưa ngăn được, giải thích ngay cho khách rằng lịch đang được xem xét thay đổi; không coi việc dừng nhắc là bằng chứng đội đã dừng chuyến.
3. **Điều phối:** liên hệ đội để xác minh có thể dừng hoặc đổi chuyến không, đồng thời kiểm tra năng lực sáng mai. Ghi phản hồi từng bên vào cùng hồ sơ; chưa có phản hồi thì giữ trạng thái chờ, không tự hủy lịch đã xác nhận hoặc chốt lịch mới.
4. **Điều phối:** cập nhật tiến độ cho khách trước 14:00 dù chưa có kết luận. Khi có phương án khả thi, xin khách chấp nhận, chốt phiên bản lịch mới với đội và cập nhật các kênh; nếu chưa có phương án, nêu người theo dõi và hẹn lần cập nhật tiếp theo có thể đáp ứng.

Thông điệp phù hợp trong lúc chờ: “Chúng tôi đã ghi nhận yêu cầu đổi lịch của anh/chị. Đội đang trên đường nên chúng tôi đang kiểm tra khả năng dừng chuyến và chỗ trống sáng mai; hai việc này chưa được xác nhận. Điều phối đang theo dõi và sẽ cập nhật cho anh/chị trước 14:00 hôm nay.” Thông điệp chỉ cam kết mốc phản hồi có trong đề, không hứa một kết quả chưa có bằng chứng.

### Đáp án Bài 3. Tính chỉ số mà không che ca chưa xong

| Chỉ số | Phép tính | Kết quả |
|---|---|---|
| Tiếp nhận đúng hạn | 42 / 50 | 84% |
| Hoàn tất đúng khung giờ đầu | 35 / 50 | 70% |
| Hoàn tất trong cửa sổ bảy ngày | (35 + 10) / 50 | 90% |
| Còn mở khi hết cửa sổ | 5 / 50 | 10% |
| Công điều phối trung bình trên mỗi đơn | 600 / 50 | 12 phút/đơn |

Giữ mẫu số 50 vì cả nhóm được quan sát đầy đủ, kể cả năm đơn còn mở. Có thể kết luận 90% đạt kết quả trong cửa sổ, nhưng chỉ 70% giữ đúng khung giờ đầu. Không thể kết luận tám đơn tiếp nhận trễ gây ra các đơn hoàn tất muộn hoặc còn mở: chưa có dữ liệu giao giữa các nhóm, và ngay cả khi đối chiếu được từng đơn vẫn cần kiểm chứng nguyên nhân khác.

### Đáp án Bài 4. Tìm điểm đứt gãy và thiết kế thử nghiệm tổng hợp

**Kết quả và phạm vi:** khách có bàn được giao, lắp đúng và dùng được; phạm vi từ chọn lịch đến xác minh kết quả, gồm đổi lịch và điều kiện vào tòa nhà. Có thể nghiên cứu thêm bước chọn sản phẩm nếu bằng chứng cho thấy kích thước hoặc khả năng vận chuyển là nguồn lỗi chính.

**Điểm đứt gãy:** thông báo xác nhận vượt bằng chứng; điều phối chuyển danh sách nhưng không biết ai nhận; đổi lịch qua tổng đài không đến người thực hiện; giao hàng bị đánh đồng với lắp xong; điều kiện thang hàng chỉ xuất hiện khi quá muộn. Đây là những vấn đề thể hiện trong mô tả. Chưa thể kết luận thiếu người, ứng dụng chậm hay đối tác thiếu trách nhiệm nếu chưa có thêm bằng chứng.

**Bàn giao:** mỗi lịch có mã tham chiếu; điều phối chuyển thông tin đủ để đội đánh giá; đội nhận hoặc từ chối từng ca; trước khi có xác nhận, điều phối vẫn theo dõi. Hết hạn phản hồi thì cảnh báo cho người điều phối phụ trách, không tự đổi thành đã xác nhận. Nếu không đáp ứng, khách được biết lựa chọn tiếp theo. Thời hạn cụ thể cần thống nhất dựa trên giờ hoạt động, năng lực và mức cam kết với khách.

**Gói thử nhỏ:** đổi nội dung thành “Đang chờ xác nhận”; dùng một hàng đợi có phân quyền để nhận/từ chối và ghi lịch mới nhất; tổng đài bắt buộc cập nhật vào cùng hồ sơ khi đổi lịch; tách giao hàng khỏi lắp đặt; hỏi điều kiện vào tòa nhà ở bước phù hợp. Thử với một nhóm nhân viên và phạm vi đơn hạn chế, ghi công sức thủ công và kiểm tra mỗi ngày xem có ca bị bỏ quên không. Đây là gói cần phối hợp vận hành, không chỉ giao cho nhóm thiết kế sửa câu chữ.

**Đo lường:**

- Kết quả: tỷ lệ đơn đủ điều kiện có bàn dùng được trong cửa sổ theo dõi đã thống nhất. Nguồn: hồ sơ giao, lắp và xác minh kết quả; không dùng riêng trạng thái giao hàng.
- Bàn giao thứ nhất: tỷ lệ lịch được nhận hoặc từ chối trong hạn. Mẫu số là các lịch được bàn giao đủ điều kiện, có mốc gửi và phản hồi rõ ràng. Đây là chỉ số phản hồi, không đồng nghĩa với tỷ lệ nhận thực hiện.
- Bàn giao thứ hai: tỷ lệ yêu cầu đổi lịch được cập nhật và xác nhận với đội trước hạn tác nghiệp đã quy định. Mẫu số là yêu cầu đổi lịch hợp lệ; lưu thời điểm khách yêu cầu, thời điểm cập nhật và xác nhận của đội. Báo riêng trường hợp khách yêu cầu quá sát giờ.
- Bảo vệ: số phút điều phối trung bình trên mỗi đơn và lượng việc tồn theo người phụ trách. Nguồn: ghi nhận công việc trong thử nghiệm. Nếu kết quả tốt hơn chỉ nhờ làm thêm giờ liên tục, chưa đủ cơ sở mở rộng.

Một đáp án tốt không chỉ thêm nút “Liên hệ hỗ trợ”. Nó làm rõ ai phải làm gì để kết quả tiến triển, làm sao biết điều đó đã xảy ra và người dùng được bảo vệ thế nào khi bàn giao không thành công.

</details>

## Câu hỏi tự kiểm tra

1. Một nhân viên điều phối dùng bảng tính nội bộ có thuộc “quy trình ngoài sản phẩm” không? Vì sao ranh giới này không đồng nghĩa với ranh giới công nghệ?
2. Bản đồ hành trình người dùng và service blueprint trả lời hai câu hỏi khác nhau nào? Vì sao nên liên kết chúng?
3. Khi nào xác nhận kỹ thuật đủ để chuyển trách nhiệm theo dõi sang bên nhận? Cần phân biệt những bằng chứng nào?
4. Nếu hệ thống bỏ qua mọi ca còn mở khi tính thời gian chờ, điều gì có thể xảy ra với kết luận và quyết định ưu tiên?
5. Vì sao phải giữ cả mã đơn, mã lịch hẹn và mã lần bàn giao thay vì chỉ dùng số điện thoại để nối các kênh?
6. Vì sao giảm cuộc gọi hỗ trợ hoặc tăng tỷ lệ đội bấm nhận việc chưa đủ chứng minh trải nghiệm được cải thiện?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. **Có, nếu bảng tính phục vụ phần thực hiện ngoài sản phẩm đang thiết kế.** Hoạt động vẫn có công nghệ và có thể thuộc cùng doanh nghiệp; ranh giới ở đây giúp tìm các phụ thuộc ảnh hưởng đến trải nghiệm, không phải tách mọi việc thành trực tuyến hoặc hoàn toàn thủ công.
2. **Bản đồ hành trình hỏi người dùng làm gì, cần gì và gặp trở ngại ở đâu; service blueprint hỏi hoạt động, vai trò và hệ thống phía sau tạo ra trải nghiệm đó thế nào.** Liên kết hai bản cho phép truy từ trở ngại nhìn thấy đến bàn giao cần thay đổi, thay vì chỉ sửa màn hình hoặc liệt kê tác vụ nội bộ.
3. **Xác nhận kỹ thuật một mình không đủ.** Nó chỉ chứng minh thông điệp đến hệ thống; xác nhận nghiệp vụ mới chứng minh bên có quyền đã nhận trách nhiệm. Trước mốc được thỏa thuận đó, bên gửi hoặc điều phối vẫn theo dõi; xác nhận kết quả lại là bằng chứng riêng để đóng công việc.
4. **Thời gian chờ có thể trông ngắn hơn vì các ca kẹt lâu nhất chưa được tính.** Nhóm dễ bỏ ưu tiên xử lý hàng đợi tồn và tưởng cải tiến đã hiệu quả. Phải báo thêm số ca mở, tuổi ca và phạm vi quan sát, không tự gán cho ca mở thời gian hoàn tất bằng không.
5. **Các mã biểu diễn các đơn vị khác nhau:** một đơn có thể có nhiều lịch và mỗi lịch có thể cần nhiều lần bàn giao. Giữ quan hệ mã giúp nhận biết gửi lại, lượt bổ sung và lịch sử lời hứa; số điện thoại không phân biệt được các ca, có thể thay đổi và là dữ liệu cá nhân không nên dùng làm mã công khai.
6. **Chỉ số trung gian có thể được cải thiện mà kết quả không đổi.** Giấu kênh hỗ trợ làm cuộc gọi giảm; bấm nhận rồi để đó làm tỷ lệ tiếp nhận tăng. Cần đối chiếu với kết quả dùng được, đúng hẹn, ca còn mở và công sức của khách lẫn nhân viên để phát hiện việc đẩy khó khăn sang nơi khác.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ nhóm người dùng, điểm bắt đầu, kết quả ngoài đời và bằng chứng kết thúc; không dừng ở thanh toán hoặc giao kiện nếu còn phần dịch vụ chưa xong.
- [ ] Bản đồ nối từng điểm chạm số với vai trò thực hiện, phụ thuộc và nguồn bằng chứng; phân biệt hiện trạng quan sát được với thiết kế đề xuất.
- [ ] Mỗi bàn giao có mã, đầu vào đủ, bên nhận có quyền, điều kiện tiếp nhận và người theo dõi trong lúc chờ.
- [ ] Hạn phản hồi được định nghĩa theo giờ hoạt động, có quy tắc tính ngoài giờ; diễn tập được ca quá hạn cùng hàng đợi ngoại lệ và mốc báo khách tiếp theo.
- [ ] Nội dung trên ứng dụng, tổng đài và kênh đối tác phân biệt đã gửi, đã tiếp nhận, đã xác nhận lịch và đã đạt kết quả bằng đúng mức bằng chứng.
- [ ] Ca đổi lịch qua điện thoại được thử xuyên kênh: có phiên bản lịch, kiểm tra khả năng dừng thực tế và vô hiệu thông báo cũ; không tự hứa lịch mới chưa có năng lực.
- [ ] Ca thiếu linh kiện hoặc không thể vào tòa nhà không bị đóng hoàn tất; việc phục hồi gắn với đơn gốc, có người phụ trách và lần cập nhật tiếp theo.
- [ ] Cập nhật gửi lại hoặc đến sai thứ tự không tạo thêm chuyến hay ghi đè lịch hiện hành; kiểm tra được lịch sử thay đổi và cách đối soát mâu thuẫn.
- [ ] Quyền truy cập hồ sơ tác nghiệp được kiểm tra theo vai trò; bản đồ và dữ liệu phân tích dùng chung không lộ địa chỉ, số liên hệ hoặc lịch sử không cần thiết.
- [ ] Chỉ số có mẫu số, cửa sổ theo dõi và nguồn dữ liệu rõ; tách hoàn tất đúng lịch đầu, hoàn tất muộn và còn mở, không loại ca khó khỏi mẫu để làm đẹp kết quả.
- [ ] Phép thử có phạm vi, người hỗ trợ, chỉ số bảo vệ và điều kiện tạm dừng; có phương án xử lý đơn đang chờ nếu ngừng nhận thêm lịch.

## 11. Những nguyên tắc cần giữ khi áp dụng

- Lấy kết quả ngoài đời của người dùng làm điểm kết thúc, không lấy sự kiện thuận tiện nhất để đo.
- Tách yêu cầu được gửi, trách nhiệm được tiếp nhận và kết quả được hoàn tất.
- Mỗi bàn giao và mỗi đoạn chờ phải có người theo dõi, thời hạn và đường xử lý thất bại.
- Trạng thái hiển thị phải trung thực với bằng chứng và độ mới của dữ liệu.
- Nối các kênh bằng hồ sơ liên kết, nhưng chỉ chia sẻ dữ liệu cần thiết cho đúng vai trò.
- Ưu tiên cải tiến đồng thời giảm khó khăn cho người dùng và phù hợp năng lực thực hiện.
- Đo toàn hành trình để tránh tối ưu một bước bằng cách đẩy thời gian, công sức hoặc rủi ro sang bước khác.

Một hành trình được liên kết tốt không có nghĩa mọi hoạt động đều phải diễn ra bên trong ứng dụng. Nó có nghĩa người dùng đi qua các kênh và các bên khác nhau mà không phải tự giải thích lại, tự tìm người chịu trách nhiệm hoặc tự đoán lời hứa nào còn hiệu lực.

## Tài liệu tham khảo

Các hướng dẫn chính thức dưới đây thuộc bối cảnh dịch vụ công; dùng để tra cứu cách nối hành trình và vận hành, không coi các mốc thời gian giả định trong bài là quy định của những nguồn này.

1. [GOV.UK Service Standard, điểm 3: Provide a joined up experience across all channels](https://www.gov.uk/service-manual/service-standard/point-3-join-up-across-channels). Tra cứu cách phối hợp kênh trực tuyến, điện thoại, giấy và trực tiếp với nhân viên vận hành; bao gồm xử lý các quy trình nội bộ cản trở trải nghiệm liền mạch.
2. [GOV.UK Service Manual: Creating an experience map](https://www.gov.uk/service-manual/user-research/creating-an-experience-map). Tra cứu cách tổng hợp bằng chứng từ nhiều người dùng thành các giai đoạn, điểm chạm, phụ thuộc liên bộ phận và điểm đứt gãy của hành trình.
3. [GOV.UK Service Standard, điểm 10: Define what success looks like and publish performance data](https://www.gov.uk/service-manual/service-standard/point-10-define-success-publish-performance-data). Tra cứu việc xác định thành công theo vấn đề cần giải quyết, kết hợp nghiên cứu người dùng với dữ liệu hiệu suất từ cả kênh trực tuyến và ngoại tuyến.
4. [NHS digital service manual, điểm 2 và 3: Solve a whole problem and provide a joined up experience](https://service-manual.nhs.uk/standards-and-technology/service-standard-points/2-and-3-work-towards-solving-a-whole-problem-and-provide-a-joined-up-experience). Tra cứu cách phối hợp giữa các tổ chức và nhân viên tuyến đầu, thử hành trình qua nhiều kênh và giảm việc người dùng phải cung cấp lại thông tin trong khi vẫn bảo vệ riêng tư.
