# Thiết kế giới thiệu, chia sẻ và cộng tác tạo giá trị cho người tham gia

> **Trọng tâm bài học:** Thiết kế giới thiệu, chia sẻ và cộng tác từ công việc và lợi ích của cả người gửi lẫn người nhận, rồi nối lời mời với hành động có ích có thể đo được. **Nguyên tắc cốt lõi:** Không đánh đổi quyền kiểm soát dữ liệu và sự tin cậy để tăng số lời mời; chỉ mở rộng khi có bằng chứng về giá trị tăng thêm và giới hạn an toàn được đáp ứng.

## Mục tiêu học tập

- Phân biệt giới thiệu sản phẩm, chia sẻ một đối tượng và cộng tác trong một công việc.
- Thiết kế lời mời dựa trên lợi ích của cả người gửi lẫn người nhận.
- Xác định quyền truy cập, thời điểm đề nghị chia sẻ và hành động giá trị đầu tiên.
- Đo vòng lặp tăng trưởng mà không nhầm thao tác gửi với người dùng mới có giá trị.
- Lập thử nghiệm và lộ trình với chỉ số kết quả, chi phí và giới hạn an toàn rõ ràng.

Một sản phẩm không tăng trưởng bền vững chỉ vì có nút “Mời bạn bè”. Người gửi cần có lý do chính đáng để gửi; người nhận cần hiểu mình nhận được gì; cả hai cần chạm tới giá trị thật sau lời mời. Nếu lời mời chỉ phục vụ chỉ tiêu tăng người dùng của doanh nghiệp, nó dễ trở thành một bước làm phiền trong trải nghiệm.

Trong quản lý sản phẩm, thiết kế giới thiệu, chia sẻ và cộng tác là bài toán nối ba việc: xác định vấn đề của các bên, kiểm chứng giả thuyết về giá trị chung và dùng số liệu để quyết định có nên mở rộng cơ chế tăng trưởng đó hay không. Bài học này tập trung vào quyết định sản phẩm, không xem lan truyền là mục tiêu độc lập với định vị, chất lượng sử dụng và khả năng giữ chân.

Các sản phẩm, dữ kiện và số liệu trong bài đều là tình huống minh họa, không phải kết quả thực tế của một doanh nghiệp.

## 1. Bắt đầu từ giá trị của công việc, không bắt đầu từ kênh lan truyền

Giả sử **Kế Hoạch Nhóm** giúp một nhóm nhỏ lập lịch sự kiện, phân công việc và theo dõi tiến độ. Người tổ chức có thể tự dùng danh sách việc cá nhân. Khi thêm người cùng làm, họ bớt phải hỏi tình hình qua nhiều cuộc trò chuyện. Người được mời có thể thấy ngay phần việc của mình, cập nhật tình trạng và biết thay đổi nào ảnh hưởng đến họ.

Giá trị chung nằm ở việc phối hợp tốt hơn. Một lời mời thành công không dừng ở “người nhận đã đăng ký”, mà tiến tới “người nhận đã nhận việc và cả nhóm nhìn thấy trạng thái mới”.

So sánh hai giả thuyết:

> Nếu hiển thị cửa sổ mời bạn bè ngay sau đăng ký, số lời mời sẽ tăng.

> Nếu người tổ chức có thể gửi một đầu việc cụ thể kèm ngữ cảnh và quyền phù hợp, người nhận sẽ dễ tham gia công việc, làm giảm trao đổi nhắc việc ngoài sản phẩm.

Giả thuyết đầu chỉ mô tả cơ chế phân phối. Giả thuyết sau nêu vấn đề, đối tượng, giải pháp và giá trị cần kiểm chứng. Chưa có bằng chứng rằng giả thuyết sau đúng, nhưng nó cho phép nhóm sản phẩm tìm hiểu nguyên nhân khi kết quả không như mong muốn.

Trước khi thiết kế, cần trả lời:

1. Công việc nào đã khiến người dùng cần phối hợp với người khác?
2. Họ đang chuyển thông tin hoặc giới thiệu công cụ bằng cách nào?
3. Ai chịu bất tiện trong cách làm hiện tại?
4. Sản phẩm có tạo lợi ích cho người nhận ngay, hay buộc họ làm nhiều việc chỉ để người gửi được lợi?
5. Nếu không gửi lời mời, người dùng có còn thực hiện được phần việc hợp lý của mình không?

Không phải sản phẩm nào cũng cần tính năng cộng tác. Với một công cụ chủ yếu phục vụ nhu cầu riêng tư, chia sẻ bản kết quả có thể phù hợp hơn việc kéo người nhận vào một không gian chung. Chọn cơ chế phải nhất quán với định vị sản phẩm.

## 2. Phân biệt giới thiệu, chia sẻ và cộng tác

Ba cơ chế có thể nối tiếp nhau, nhưng không nên gom thành một chỉ số “viral”.

| Cơ chế | Thứ được chuyển đi | Lợi ích chính của người nhận | Dấu hiệu giá trị phù hợp |
|---|---|---|---|
| Giới thiệu sản phẩm | Khuyến nghị sử dụng một công cụ hoặc dịch vụ | Tìm được cách giải quyết vấn đề của chính mình | Bắt đầu và lặp lại hành vi cốt lõi của sản phẩm |
| Chia sẻ | Một tài liệu, kết quả, kế hoạch hoặc nội dung cụ thể | Đọc, nhận, đánh giá hoặc sử dụng đối tượng đó | Xem được phần cần thiết và hoàn thành mục đích nhận |
| Cộng tác | Quyền và ngữ cảnh để cùng thực hiện một công việc | Tham gia đóng góp, phối hợp và nhận phản hồi | Có đóng góp hữu ích vào kết quả chung |

### 2.1. Giới thiệu không nhất thiết có phần thưởng

Người dùng có thể giới thiệu vì sản phẩm giúp họ giải quyết một vấn đề, vì họ tin người nhận cũng có vấn đề đó, hoặc vì sản phẩm giúp công việc giữa hai người thuận tiện hơn. Ưu đãi chỉ là một cơ chế hỗ trợ, không thay thế sự phù hợp.

Nếu có thưởng, phải công bố điều kiện rõ ràng: ai đủ điều kiện, sự kiện nào làm phát sinh thưởng, mức thưởng, giới hạn, thời điểm nhận và cách xử lý hủy giao dịch. Không giấu lợi ích mà người giới thiệu nhận được khi thông tin đó ảnh hưởng đến cách người nhận đánh giá lời khuyên.

### 2.2. Chia sẻ có thể tạo giá trị mà không tạo tài khoản mới

Một bản kế hoạch chỉ đọc có thể giúp người nhận xác nhận thời gian mà không cần đăng ký. Đây có thể là một trải nghiệm chia sẻ tốt dù không tạo thêm tài khoản.

Nếu mục tiêu là giảm việc gửi tệp qua lại, chỉ số tốt có thể là tỷ lệ người nhận truy cập đúng phiên bản và hoàn tất xác nhận. Ép mọi người đăng ký để tăng số tài khoản có thể làm hỏng chính giá trị đó.

### 2.3. Cộng tác cần nhiều hơn quyền chỉnh sửa

Người tham gia còn cần biết:

- Đây là không gian nào và ai đang mời mình?
- Mình cần làm gì, khi nào và vì sao?
- Có thể xem, bình luận hay sửa những phần nào?
- Điều mình làm sẽ được ai nhìn thấy?
- Khi không muốn tham gia nữa thì rời đi bằng cách nào?

Một sản phẩm có nhiều người trong cùng workspace nhưng không ai hiểu vai trò chưa chắc có cộng tác thực sự.

## 3. Lập bản đồ giá trị cho tất cả người bị ảnh hưởng

Không chỉ có hai vai “người mời” và “người được mời”. Một lời mời vào dự án có thể ảnh hưởng đến thành viên cũ, chủ sở hữu dữ liệu và người quản trị tổ chức.

Với Kế Hoạch Nhóm, có thể lập bản đồ như sau:

| Bên tham gia | Việc muốn hoàn thành | Giá trị mong đợi | Chi phí hoặc rủi ro | Quyết định thiết kế |
|---|---|---|---|---|
| Người tổ chức | Phân công và biết tiến độ | Bớt nhắc việc, thông tin tập trung | Mất công hướng dẫn, gửi nhầm người | Mời từ đầu việc cụ thể, có xem trước người nhận và quyền |
| Người được mời | Biết phần việc và phản hồi nhanh | Đủ ngữ cảnh, không phải hỏi lại | Đăng ký dài, thông báo thừa, lộ thông tin cá nhân | Hiển thị nhiệm vụ liên quan trước, thiết lập thông báo rõ ràng |
| Thành viên hiện tại | Tiếp tục làm việc ổn định | Có thêm người đóng góp đúng chỗ | Dữ liệu bị sửa nhầm, nhiễu thông báo | Quyền tối thiểu, lịch sử thay đổi, tùy chọn theo dõi |
| Chủ workspace | Kiểm soát dữ liệu và chi phí | Nhóm phối hợp nhưng không vượt phạm vi | Link bị chuyển tiếp, phát sinh phí không biết trước | Thu hồi quyền, hạn chế phạm vi và báo tác động chi phí |

Một thiết kế không cân bằng thường tối ưu lợi ích của người gửi bằng cách chuyển chi phí sang người nhận. Ví dụ: tự gửi nhiều tin nhắc giúp tăng khả năng có người bấm vào, nhưng có thể khiến người nhận cảm thấy bị làm phiền và mất tin tưởng vào người giới thiệu.

### Kiểm chứng trước khi làm giao diện hoàn chỉnh

Có thể bắt đầu bằng phỏng vấn và quan sát một lần phối hợp thực tế:

- Đề nghị người tổ chức kể lại lần gần nhất phải gửi kế hoạch cho người khác.
- Xin xem luồng thao tác với dữ liệu đã được phép dùng hoặc đã ẩn thông tin nhạy cảm.
- Hỏi người nhận xem họ cần biết điều gì trước khi chấp nhận tham gia.
- Cho hai bên thử bản mẫu với một nhiệm vụ cụ thể, thay vì chỉ hỏi “Bạn có thích tính năng này không?”.

Tách phát biểu thành bằng chứng và suy đoán. “Người tham gia hỏi lại thời hạn ba lần trong buổi thử” là quan sát. “Thêm chữ thời hạn sẽ tăng tỷ lệ giữ chân” vẫn là giả thuyết cần kiểm chứng.

## 4. Thiết kế hành trình từ lý do gửi đến giá trị đầu tiên

Một hành trình cơ bản:

```mermaid
flowchart TD
    A["Người gửi gặp nhu cầu phối hợp"] --> B["Chọn đối tượng và người nhận"]
    B --> C["Xác nhận phạm vi chia sẻ"]
    C --> D["Người nhận nhận ngữ cảnh tối thiểu"]
    D --> E{"Lời mời còn hợp lệ và đúng tài khoản?"}
    E -->|Không| X["Không mở nội dung; hướng dẫn khắc phục"]
    E -->|Có| F{"Chấp nhận tham gia?"}
    F -->|Không| Y["Từ chối; dừng nhắc lời mời"]
    F -->|Có| G["Vào đúng đối tượng với quyền phù hợp"]
    G --> H["Hoàn thành hành động hữu ích đầu tiên"]
    H --> I["Nhìn thấy kết quả và phản hồi"]
    I --> J["Quay lại khi có nhu cầu thật"]
```

Mỗi đoạn cần có tiêu chí hoàn thành riêng. Không dùng một nút “Chia sẻ” để đại diện cho cả hành trình.

### 4.1. Chọn đúng đối tượng được chia sẻ

Đối tượng tốt thường là thứ đã có giá trị: đầu việc đã có mô tả, bản kế hoạch đã có lịch trình hoặc kết quả đã sẵn sàng để xem. Đối tượng trống khiến người nhận không hiểu vì sao mình có mặt.

Trong ví dụ, lời mời “Tham gia workspace mới” yếu ngữ cảnh hơn lời mời “Bạn phụ trách xác nhận địa điểm cho buổi sinh hoạt; hạn phản hồi nằm trong đầu việc này”. Tuy nhiên, nội dung lời mời không được tiết lộ chi tiết nhạy cảm ra email hoặc màn hình xem trước khi người nhận chưa được xác thực.

### 4.2. Chọn đúng thời điểm

Có thể đề nghị mời cộng tác viên sau khi người tổ chức tạo xong một đầu việc cần bàn giao. Đây là thời điểm gắn với nhu cầu thật. Ngược lại, yêu cầu tải toàn bộ danh bạ ngay sau đăng ký tạo một bước xin dữ liệu lớn trước khi người dùng hiểu lợi ích.

Không phải lúc nào cũng chờ đến cuối luồng. Nếu giá trị cốt lõi chỉ xuất hiện khi hai người cùng tham gia, có thể đưa lời mời sớm nhưng cần giải thích rõ và giảm công chuẩn bị. Câu hỏi quyết định là: người dùng đã hiểu đủ để mời đúng người vào đúng việc chưa?

### 4.3. Đặt ngữ cảnh vào trải nghiệm của người nhận

Một lời mời cần cho biết người mời, sản phẩm, lý do nhận và hành động mong đợi. Lời kêu gọi nên mô tả công việc, chẳng hạn “Xem đầu việc được giao”, thay vì chỉ dùng “Tham gia ngay”.

Trang đích cần xử lý:

- Người nhận đã có tài khoản hoặc chưa có tài khoản.
- Người nhận đang đăng nhập bằng tài khoản khác.
- Link đã hết hạn, bị thu hồi hoặc không còn quyền.
- Người nhận từ chối hoặc cho rằng được mời nhầm.
- Đối tượng đã thay đổi hoặc bị xóa từ lúc gửi.

Nếu cần đăng nhập để bảo vệ nội dung, sau khi đăng nhập phải đưa họ trở lại đúng đối tượng. Không để người nhận hoàn tất đăng ký rồi lạc vào trang chủ trống.

### 4.4. Giảm ma sát có chọn lọc

Cho xem trước có thể giảm do dự, nhưng không đồng nghĩa với công khai toàn bộ dữ liệu. Với nội dung nhạy cảm, chỉ nên hiển thị thông tin tối thiểu để nhận diện lời mời; quyền xem nội dung đầy đủ cần được kiểm tra theo thiết kế truy cập.

Đăng ký ngắn hơn là một giả thuyết cải thiện chuyển đổi. Bỏ kiểm tra danh tính ở nơi cần bảo vệ dữ liệu không phải là tối ưu tăng trưởng hợp lý.

## 5. Cộng tác: thiết kế kết quả chung và quyền kiểm soát

### 5.1. Vai trò phải gắn với khả năng cụ thể

Các nhãn “khách”, “thành viên” hay “quản trị” chỉ hữu ích khi người dùng hiểu chúng cho phép làm gì. Khi mời, nên nêu quyền bằng ngôn ngữ công việc:

- Chỉ xem đầu việc được chia sẻ.
- Bình luận và cập nhật phần việc của mình.
- Chỉnh sửa toàn bộ dự án.
- Quản lý thành viên và cấu hình workspace.

Không mặc định cấp quyền rộng nhất chỉ để giảm một bước chọn. Người gửi phải có thẩm quyền cấp quyền đó. Một người có quyền đọc tài liệu không tự nhiên có quyền mời thêm người đọc.

### 5.2. Phản hồi giúp đóng vòng cộng tác

Người nhận cập nhật “đã xác nhận địa điểm”, người tổ chức nhìn thấy cập nhật và kế hoạch chung thay đổi tương ứng. Đây là vòng phản hồi tạo giá trị. Nếu người nhận thao tác nhưng người gửi vẫn phải nhắn hỏi lại, sản phẩm chưa loại bỏ được vấn đề ban đầu.

Cần xác định:

- Ai cần biết một thay đổi và bằng kênh nào?
- Thay đổi có cần xác nhận không, hay chỉ cần hiển thị trong lịch sử?
- Hai người sửa cùng một thông tin thì xử lý thế nào?
- Có thể khôi phục thay đổi nhầm không?
- Người rời dự án còn nhìn thấy gì và thông báo nào dừng lại?

PM không nhất thiết quyết định thuật toán xử lý xung đột, nhưng phải làm rõ hành vi người dùng mong đợi và mức độ mất mát không thể chấp nhận.

### 5.3. Không biến cộng tác thành cuộc đua thông báo

Số lượt nhắc hoặc lượt mở thông báo không phải kết quả cuối. Có thể dùng thông báo gộp, theo dõi theo đầu việc và tùy chọn tắt từng loại để giảm nhiễu. Một lời nhắc hữu ích phải dựa trên trạng thái thật, không tạo cảm giác khẩn cấp giả.

Thiết kế cách dừng cũng là thiết kế tăng trưởng: từ chối lời mời, hủy đăng ký nhận tin không cần thiết, rời nhóm và thu hồi link phải đủ rõ để các bên giữ quyền kiểm soát.

## 6. Hiểu vòng lặp tăng trưởng và giới hạn của nó

Với Kế Hoạch Nhóm, vòng lặp kỳ vọng có thể là:

```text
Người tổ chức nhận giá trị từ kế hoạch
    → Mời người cần phối hợp
    → Người nhận đóng góp và nhận giá trị
    → Nhóm phối hợp tốt hơn, tiếp tục sử dụng
    → Một số người mở kế hoạch mới khi có nhu cầu thật
    → Lại mời người phù hợp
```

Không phải mọi lời mời đều mở rộng vòng lặp:

- Mời một người đã sử dụng sản phẩm có thể tăng độ sâu cộng tác nhưng không tạo người dùng mới.
- Người nhận chỉ xem một lần có thể hoàn thành việc cần làm, nhưng chưa trở thành người dùng quay lại.
- Tạo thêm workspace chưa chắc là tăng trưởng nếu chỉ tách một nhóm cũ thành nhiều không gian.
- Nhiều thành viên có thể làm tăng giá trị phối hợp, nhưng cũng có thể tăng nhiễu và chi phí. Không tự động kết luận có hiệu ứng mạng.

### 6.1. Một phép tính mô tả vòng mời

Xét một nhóm người dùng nguồn cố định và những người nhận mới được gán duy nhất cho nhóm nguồn đó:

- **U**: số người dùng nguồn đủ điều kiện.
- **S**: số người trong U tạo ít nhất một lời mời hợp lệ.
- **I**: số người nhận mới, phân biệt, có lời mời hợp lệ từ S.
- **A**: số người trong I chấp nhận lời mời trong cửa sổ quy định.
- **Q**: số người trong A đạt điều kiện kích hoạt có giá trị trong cửa sổ quy định.

Khi các tập này được nối đúng và mỗi người nhận chỉ thuộc một nguồn:

```text
Q / U = (S / U) × (I / S) × (A / I) × (Q / A)
```

Ví dụ: U = 100, S = 40, I = 80, A = 40, Q = 24.

```text
Tỷ lệ người gửi = 40 / 100 = 40%
Người nhận mới trên mỗi người gửi = 80 / 40 = 2
Tỷ lệ chấp nhận = 40 / 80 = 50%
Tỷ lệ kích hoạt sau chấp nhận = 24 / 40 = 60%
Người nhận mới được kích hoạt trên mỗi người nguồn = 24 / 100 = 0,24
```

Đây là phép phân rã quan sát, không chứng minh rằng lời mời gây ra toàn bộ 24 lượt kích hoạt. Một số người có thể tự tìm đến sản phẩm dù không được mời. Nó cũng không chứng minh tăng trưởng tự duy trì: còn thiếu tỷ lệ quay lại, khả năng người nhận trở thành người gửi, thời gian hoàn tất vòng lặp và chi phí phục vụ.

### 6.2. Cửa sổ và trùng lặp làm thay đổi ý nghĩa số liệu

Ví dụ nhóm quy định: nguồn được mời trong tuần đầu kể từ lúc đủ điều kiện; chấp nhận trong bảy ngày kể từ lời mời đầu; kích hoạt trong bảy ngày sau chấp nhận. Phải đợi mọi cửa sổ liên quan đóng trước khi so sánh các nhóm nguồn, không lấy nhóm mới hai ngày tuổi so với nhóm đã quan sát đầy đủ.

Nếu ba người cùng mời một người nhận, không được tính ba người mới. Cần có quy tắc gán nguồn được chốt trước, chẳng hạn lời mời hợp lệ sớm nhất trong phạm vi đo. Tách người đã có tài khoản khỏi người thực sự mới. Nếu chưa nhận diện được trùng lặp ở bước đầu, báo chỉ số tạm thời và giới hạn dữ liệu, không gọi số link được tạo là số người nhận duy nhất.

Với kênh chia sẻ ngoài sản phẩm, sự kiện mở bảng chia sẻ hoặc sao chép link không chứng minh lời mời đã được gửi hay được chuyển phát. Chỉ báo những gì có thể quan sát; không dựng thêm một tầng “đã nhận” từ dữ liệu không có.

## 7. Xây dựng hệ đo từ giá trị đến hành vi

### 7.1. Chọn một kết quả chính

Với một lần thử cải thiện luồng mời cộng tác của Kế Hoạch Nhóm, kết quả chính có thể là:

> Tỷ lệ workspace đủ điều kiện có ít nhất một cộng tác viên mới thực hiện hành động có ích trong bảy ngày kể từ lúc workspace được đưa vào thử nghiệm.

Trong tình huống này, “cộng tác viên mới” là người lần đầu được thêm vào workspace, có thể đã có tài khoản sản phẩm. “Hành động có ích” là tự mình nhận một đầu việc hoặc cập nhật trạng thái một đầu việc thực, không tính mở trang, chấp nhận lời mời hay hành động do người tổ chức làm hộ.

Đây là thước đo cộng tác ở cấp workspace, **khác** thước đo người dùng mới ở phần vòng lặp. Muốn đánh giá thu hút người dùng mới, phải tách tiếp nhóm chưa từng có tài khoản trước lời mời. Không đổi định nghĩa “mới” theo cách có lợi cho báo cáo.

Một hành động có ích đầu tiên vẫn chỉ là dấu hiệu sớm. Cần theo dõi thêm nhóm có tiếp tục phối hợp và hoàn tất công việc ở kỳ sau hay không.

### 7.2. Các lớp chỉ số hỗ trợ

| Lớp | Câu hỏi | Ví dụ chỉ số |
|---|---|---|
| Tiếp cận | Bao nhiêu người có cơ hội dùng luồng mời? | Workspace đủ điều kiện, người nhìn thấy điểm vào |
| Sử dụng | Họ có bắt đầu và hoàn tất không? | Tỷ lệ tạo lời mời, lỗi gửi, tỷ lệ thu hồi |
| Người nhận | Người nhận hiểu và vào đúng chỗ không? | Truy cập lời mời, chấp nhận, lỗi tài khoản hoặc quyền |
| Giá trị | Họ có làm được việc không? | Thời gian tới đóng góp đầu tiên, tỷ lệ cộng tác có ích |
| Duy trì | Công việc chung có tiếp tục không? | Workspace tiếp tục có hoạt động phối hợp ở kỳ sau |
| Giới hạn an toàn | Tăng trưởng có gây hại không? | Báo cáo làm phiền, chia sẻ nhầm, yêu cầu hỗ trợ, chi phí thông báo |

Đừng chọn toàn bộ bảng làm chỉ số chính. Chốt một kết quả chính cho quyết định, dùng các chỉ số khác để chẩn đoán và kiểm soát tác hại.

### 7.3. Định nghĩa sự kiện theo trạng thái thực

Một hợp đồng sự kiện tối thiểu có thể gồm:

| Sự kiện | Khi nào được ghi nhận | Không được suy ra |
|---|---|---|
| `invite_created` | Hệ thống tạo thành công lời mời có mã duy nhất | Người nhận đã đọc hoặc tin đã được chuyển phát |
| `share_link_copied` | Người dùng sao chép link thành công | Link đã được gửi cho ai đó |
| `invitation_accepted` | Hệ thống xác nhận người nhận đã chấp nhận hợp lệ | Người nhận đã đóng góp |
| `collaborative_action_completed` | Hệ thống xác nhận hành động thuộc danh sách đủ điều kiện | Mọi hành động đều có chất lượng hoặc tạo giữ chân |
| `access_revoked` | Quyền hoặc lời mời được thu hồi thành công | Người đã xem trước đó chưa từng biết nội dung |

Các thuộc tính phục vụ phân tích có thể gồm mã lời mời, mã workspace, mã tài khoản giả danh, vai trò được cấp, biến thể thử nghiệm và thời điểm. Cần chống ghi lặp khi gửi lại yêu cầu hoặc đồng bộ sự kiện. Một người được mời nhiều lần không thành nhiều người kích hoạt.

Chỉ thu thập dữ liệu cần thiết cho câu hỏi đo lường, giới hạn truy cập và thời gian lưu. Không ghi nội dung tài liệu, toàn bộ danh bạ hoặc thông tin liên hệ thô vào log phân tích chỉ để tiện truy vấn. Mã giả danh vẫn cần được bảo vệ, không mặc nhiên là dữ liệu vô danh.

## 8. Thử nghiệm mà không nhầm tương quan với tác động

Giả sử quan sát thấy nhóm mời nhiều người giữ chân tốt hơn. Có ít nhất hai cách giải thích:

1. Cộng tác giúp họ giữ chân.
2. Nhóm vốn đã có nhu cầu mạnh vừa mời nhiều người vừa giữ chân tốt.

So sánh người tự chọn mời với người không mời không đủ để tách hai khả năng này.

### 8.1. Viết giả thuyết có thể bị bác bỏ

> Với workspace mới đã tạo đầu việc đầu tiên, hiển thị lời mời ngay tại thao tác giao việc, kèm ngữ cảnh và quyền rõ ràng, sẽ tăng tỷ lệ workspace có cộng tác có ích trong bảy ngày so với luồng mời chung hiện tại, mà không làm tăng chia sẻ nhầm hoặc báo cáo làm phiền vượt giới hạn đã định.

Trước khi chạy cần chốt:

- Điều kiện tham gia và thời điểm đưa vào thử nghiệm.
- Đơn vị phân nhóm và cách giữ biến thể nhất quán.
- Định nghĩa kết quả, cửa sổ đo và nguồn dữ liệu.
- Mức cải thiện nhỏ nhất đáng đầu tư so với công sức phát triển, hỗ trợ và rủi ro.
- Giới hạn an toàn; trường hợp nào phải tạm dừng ngay.
- Kế hoạch xác định cỡ mẫu và thời gian quan sát, có tính đến chu kỳ sử dụng.

Không lấy ngưỡng cải thiện sau khi nhìn kết quả chỉ để tuyên bố chiến thắng.

### 8.2. Chú ý ảnh hưởng giữa người tham gia

Trong sản phẩm cộng tác, một người có thể ở nhiều workspace và thấy cả hai biến thể. Người ở nhóm thử nghiệm cũng có thể mời người ở nhóm đối chứng. Đây là ảnh hưởng chéo, không phải lỗi có thể bỏ qua chỉ vì công cụ A/B đã chia nhóm ngẫu nhiên.

Tài liệu [Patterns of Trustworthy Experimentation: Pre-Experiment Stage của Microsoft Research](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-pre-experiment-stage/) cũng nêu ảnh hưởng tới cộng tác viên là một vấn đề cần xét khi thiết kế phân nhóm thử nghiệm.

Đơn vị workspace có thể phù hợp nếu hành vi và trải nghiệm chủ yếu nằm trong từng workspace. Nếu các workspace giao nhau mạnh, cần xem xét phân nhóm ở cấp tổ chức hoặc cụm phù hợp, đồng thời ghi nhận độ giao nhau còn lại. Cách phân tích và cỡ mẫu phải tương ứng với đơn vị phân nhóm, không coi mọi thành viên trong cùng cụm là quan sát độc lập.

Phân tích kết quả chính trên toàn bộ workspace đã được phân nhóm đủ điều kiện, không chỉ trên workspace đã mời người. Chỉ lấy nhóm “đã mời” sẽ loại bỏ chính tác động của thiết kế lên quyết định bắt đầu mời và tạo sai lệch chọn mẫu.

### 8.3. Đọc kết quả theo quyết định sản phẩm

- Lời mời tăng nhưng hành động có ích không tăng: kiểm tra chất lượng người nhận, ngữ cảnh và trang đích; chưa mở rộng chỉ vì đầu phễu đẹp.
- Hành động có ích tăng nhưng sử dụng kỳ sau giảm: kiểm tra đây có phải tác động nhất thời, loại công việc không lặp lại hoặc định nghĩa kích hoạt quá yếu.
- Kết quả chính tăng nhưng chia sẻ nhầm tăng: sửa quyền và bước xác nhận trước khi mở rộng.
- Chưa đủ dữ liệu: không gọi là “không có tác động”; báo độ bất định và phần dữ liệu còn thiếu.

Ngay cả khi kết quả ban đầu thuận lợi, nên triển khai tăng dần với khả năng tắt tính năng và tiếp tục theo dõi. Một thử nghiệm nhỏ không đại diện cho mọi phân khúc hoặc mọi quy mô nhóm.

## 9. Nếu dùng phần thưởng, tính hiệu quả trên phần tăng thêm

Phần thưởng có thể thúc đẩy người phù hợp thử sản phẩm, nhưng cũng thu hút tài khoản chỉ săn thưởng. Thiết kế cần làm rõ hành vi đủ điều kiện, giới hạn, chống tự giới thiệu và cách xử lý gian lận, đồng thời có đường hỗ trợ khi quyết định nhầm.

Không thưởng chỉ dựa trên thao tác đăng ký nếu doanh nghiệp thực sự cần sử dụng có giá trị. Cũng không đặt điều kiện quá khó hiểu hoặc đổi điều kiện sau khi người dùng đã thực hiện theo cam kết.

Xét một chương trình giả định:

- Có 80 người đạt điều kiện nhận thưởng trong nhóm được áp dụng chương trình.
- Tổng thưởng cho người giới thiệu và người nhận là 40.000 đồng trên mỗi người đạt điều kiện.
- So sánh thử nghiệm ước tính chương trình chỉ tạo thêm 20 người đạt điều kiện so với điều sẽ xảy ra nếu không có thưởng.

```text
Tổng tiền thưởng = 80 × 40.000 = 3.200.000 đồng
Chi phí thưởng trên một người tăng thêm = 3.200.000 / 20 = 160.000 đồng
```

Nếu chỉ chia cho 80, nhóm sẽ báo 40.000 đồng và đánh giá thấp chi phí tạo tăng trưởng tăng thêm. Phần thưởng trả cho người vốn sẽ tham gia vẫn là chi phí thực của chương trình.

Giả sử mỗi người tăng thêm mang lại 180.000 đồng phần đóng góp kỳ vọng sau chi phí phục vụ biến đổi, nhưng trước tiền thưởng và các chi phí chương trình khác. Chênh lệch còn 20.000 đồng mỗi người, chưa tính vận hành, chống gian lận và độ bất định của dự báo. Đây không phải bằng chứng đủ mạnh để mở rộng ngay.

Cần dùng cùng thời hạn, cùng định nghĩa giá trị và cùng nhóm đối tượng khi so chi phí với lợi ích. Nếu chưa có dữ liệu giữ chân đủ dài, trình bày dự báo theo các kịch bản thay vì khẳng định lợi nhuận tương lai.

## 10. Ưu tiên và lập lộ trình theo rủi ro học hỏi

Không nên xây đồng thời danh bạ, bảng xếp hạng giới thiệu, phần thưởng nhiều cấp, link công khai và chỉnh sửa thời gian thực chỉ để có “bộ tính năng tăng trưởng”. Mỗi phần thêm chi phí, rủi ro và làm khó việc biết cơ chế nào thực sự có ích.

Một lộ trình khả thi cho ví dụ:

| Chặng | Việc ưu tiên | Câu hỏi cần giải đáp trước khi đi tiếp |
|---|---|---|
| Khám phá | Quan sát chuyển giao đầu việc, thử bản mẫu với cả hai bên | Vấn đề phối hợp có đủ quan trọng và lời mời có dễ hiểu không? |
| Nền tảng tin cậy | Quyền theo vai trò, lời mời hết hạn, thu hồi, trở lại đúng đối tượng | Có thể cho người khác tham gia mà không mất kiểm soát dữ liệu không? |
| Phiên bản hẹp | Mời theo đầu việc cho một phân khúc rõ ràng | Người nhận có đạt giá trị đầu tiên trong điều kiện thật không? |
| Thử nghiệm | Đo kết quả workspace và giới hạn an toàn | Thiết kế có tạo cải thiện tăng thêm đáng đầu tư không? |
| Mở rộng | Thêm kênh hoặc quy mô nhóm dựa trên bằng chứng | Giá trị và chi phí có còn phù hợp ở phân khúc tiếp theo không? |

Tính năng bảo vệ truy cập không phải món có thể bỏ vì điểm ưu tiên tăng trưởng thấp. Phần cần thiết để triển khai an toàn là điều kiện phát hành. Với phần cải tiến còn lại, cân nhắc phạm vi vấn đề, giá trị cho các bên, độ tin cậy bằng chứng, công sức và chi phí cơ hội.

Kế hoạch ra mắt cũng cần có người chịu trách nhiệm theo dõi lỗi mời, thu hồi quyền và yêu cầu hỗ trợ. Công bố tính năng phải giải thích công việc mà người dùng làm tốt hơn, không chỉ nói sản phẩm đã có khả năng “tăng kết nối”.

## 11. Sản phẩm mẫu: đặc tả luồng mời theo đầu việc

### Bối cảnh và dữ kiện đầu vào

Linh là chủ workspace Kế Hoạch Nhóm, đã tạo đầu việc `T-17` “Xác nhận địa điểm” với hạn phản hồi sau hai ngày. Linh muốn mời Nam, người chưa thuộc workspace, phụ trách việc này. Các đầu việc khác có thông tin không liên quan nên không được mở cho Nam. Đây là một ca minh họa thiết kế, không phải chính sách sẵn có của sản phẩm bên ngoài.

Phiên bản hẹp chỉ hỗ trợ lời mời gắn với một tài khoản nhận đã xác minh, một đầu việc và vai trò **người phụ trách đầu việc**. Vai trò này cho phép xem, bình luận, nhận việc và cập nhật trạng thái đầu việc đó; không cho xem danh sách việc khác, quản lý thành viên hoặc mời tiếp. Người nhận có thể đăng nhập tài khoản sẵn có hoặc tạo tài khoản mới. Lời mời hết hạn sau 72 giờ kể từ lúc tạo; hạn này là giả định của ca, khác với hạn phản hồi của công việc. Không có phần thưởng và không yêu cầu tải danh bạ.

### Đầu ra: bộ quy tắc và tiêu chí nghiệm thu

**Luồng chính hoàn chỉnh:** Linh mở `T-17` → chọn Nam và quyền người phụ trách → xem trước người nhận, phạm vi và tác động chi phí nếu có → xác nhận → hệ thống kiểm tra thẩm quyền và tạo lời mời `I-17` → Nam mở thông báo với ngữ cảnh tối thiểu → xác thực đúng tài khoản và chấp nhận → hệ thống kiểm tra lại lời mời, đối tượng, thẩm quyền cấp quyền rồi cấp quyền vào riêng `T-17` → Nam tự nhận việc → Linh thấy người phụ trách cùng lịch sử cập nhật → Nam có thể quay lại đầu việc từ danh sách việc được giao.

Thông báo trước xác thực chỉ nêu tên sản phẩm, người mời nếu được phép hiển thị và hành động “Xem lời mời cộng tác”; không chứa mô tả công việc riêng tư. Sau xác thực đúng tài khoản và kiểm tra lời mời hợp lệ, màn hình chấp nhận mới hiển thị tên việc, hạn phản hồi, phạm vi quyền và nút từ chối. Chấp nhận không tự đánh dấu đã nhận việc.

| Mã | Given — điều kiện | When — thao tác | Then — kết quả phải quan sát được |
|---|---|---|---|
| AC1 | Linh có quyền mời người vào `T-17`, Nam chưa có quyền | Linh xác nhận đúng người nhận và vai trò | Tạo một lời mời có mã duy nhất, thời điểm tạo, thời điểm hết hạn và trạng thái chờ; ghi `invite_created` sau khi lưu thành công. Chưa cấp quyền nội dung cho Nam |
| AC2 | `I-17` còn hạn, chưa bị thu hồi, `T-17` tồn tại và quyền mời còn hiệu lực | Nam xác thực đúng tài khoản, chọn chấp nhận | Cấp đúng quyền đã hiển thị vào `T-17`, ghi `invitation_accepted` một lần và đưa Nam về chính đầu việc này, không tới trang chủ trống |
| AC3 | Nam đã chấp nhận và có quyền phụ trách | Nam tự chọn nhận việc hoặc cập nhật trạng thái hợp lệ | Lưu thay đổi, hiện tác giả trong lịch sử, phản hồi cho Linh theo tùy chọn thông báo; chỉ khi thay đổi đã lưu mới ghi `collaborative_action_completed` |
| AC4 | Nam đang đăng nhập tài khoản khác tài khoản nhận | Nam mở `I-17` | Không mở tên hoặc nội dung việc; hướng dẫn đổi tài khoản mà không hiển thị đầy đủ thông tin liên hệ của người nhận. Sau đổi tài khoản, kiểm tra lại từ đầu |
| AC5 | `I-17` đã hết hạn, bị thu hồi, hoặc `T-17` đã bị xóa | Nam mở hoặc chấp nhận | Không cấp quyền và không ghi chấp nhận; hiển thị trạng thái không thể dùng lời mời. Có hướng dẫn liên hệ người mời để được kiểm tra lại, không tự khôi phục link |
| AC6 | Nam đã được cấp quyền qua `I-17` | Trang tải lại hoặc cùng yêu cầu chấp nhận được gửi lại | Không tạo thêm thành viên, quyền hoặc sự kiện chấp nhận; hiển thị trạng thái đã tham gia. Nếu quyền đã bị thu hồi thì không khôi phục từ lần chấp nhận cũ |
| AC7 | `I-17` đang chờ | Nam chọn từ chối | Đánh dấu từ chối, không cấp quyền, dừng nhắc cho lời mời này. Thông báo tiếp thị là lựa chọn riêng, không mặc nhiên được bật |
| AC8 | Nam đã tham gia `T-17` | Linh thu hồi quyền hoặc Nam rời việc | Các yêu cầu nội dung tiếp theo bị kiểm tra và từ chối, dừng thông báo liên quan; giữ lịch sử cần thiết theo chính sách. Nêu rõ thu hồi không xóa được nội dung người nhận đã xem hoặc lưu trước đó |

Thông tin cần để nối hành trình gồm `invite_id`, `workspace_id`, `task_id`, mã tài khoản giả danh của người gửi và nhận, vai trò, trạng thái, mốc thời gian và biến thể thử nghiệm nếu có. Thông tin liên hệ cần cho gửi mời được quản lý trong chức năng nghiệp vụ có kiểm soát, không sao chép nguyên văn sang log phân tích. Yêu cầu gửi lại phải được nhận diện là cùng một thao tác để tránh gửi thông báo lặp. Link chuyển tiếp cho người khác không cấp được quyền vì vẫn phải khớp tài khoản nhận đã xác minh.

**Hợp đồng đo và quyết định:** Workspace đủ điều kiện là workspace mới đã tạo đầu việc đầu tiên; ghi nhận phân nhóm trước khi thấy luồng. Kết quả chính là tỷ lệ workspace có ít nhất một cộng tác viên mới tự thực hiện hành động có ích trong bảy ngày từ phân nhóm. Một người đã có tài khoản nhưng lần đầu vào workspace vẫn có thể được tính cho kết quả cộng tác, nhưng không được báo thành người dùng sản phẩm mới. Mỗi workspace chỉ đóng góp một kết quả nhị phân, không cộng mọi thao tác thành nhiều lần kích hoạt.

Chủ sản phẩm cùng nhóm phân tích phải chốt trước cỡ mẫu, mức cải thiện đáng đầu tư, cửa sổ giữ chân kỳ sau và giới hạn báo cáo làm phiền trước khi chạy; khi chưa chốt thì chưa mở thử nghiệm. Phân tích trên toàn bộ workspace đủ điều kiện đã phân nhóm. Bất kỳ lần truy cập nội dung trái quyền nào được xác nhận đều kích hoạt dừng nhánh mời bị ảnh hưởng, vô hiệu hóa quyền sai và xử lý sự cố trước khi xem xét tăng trưởng. Không kết luận đặc tả đã thành công nếu mới đo được lời mời hoặc chấp nhận.

### Vì sao chọn thiết kế này?

1. **Gắn mời với công việc có sẵn:** Nam nhận được mục đích, phạm vi và hạn phản hồi, còn Linh giảm việc nhắc riêng. Nút mời đặt tại đầu việc tránh đòi người dùng mời khi chưa có gì hữu ích để chia sẻ.
2. **Tách phạm vi việc khỏi tư cách thành viên rộng:** Quyền người phụ trách chỉ phục vụ `T-17`; không suy ra quyền xem cả workspace. Kiểm tra lại tại lúc chấp nhận và mỗi lần truy cập xử lý được trường hợp quyền thay đổi sau lúc gửi.
3. **Tách nhận lời khỏi tạo giá trị:** AC2 chỉ xác nhận vào đúng chỗ; AC3 mới chứng minh một đóng góp đã lưu. Nhờ vậy nhóm không tối ưu một chuyển đổi hình thức rồi gọi đó là cộng tác.
4. **Thiết kế đường thoát và lỗi trước khi mở rộng:** Sai tài khoản, hết hạn, gửi lại và thu hồi đều có kết quả xác định. Cách này giảm cả mở nhầm nội dung lẫn cảm giác bị ép tham gia, đồng thời giúp đội hỗ trợ kiểm tra được lỗi.

Đây là phạm vi hẹp để kiểm chứng, không phải lời khẳng định mọi sản phẩm phải bắt đăng ký mới được chia sẻ. Đối với chia sẻ bản kế hoạch không nhạy cảm để đọc, phương án không cần tài khoản có thể phù hợp hơn sau khi xác nhận quyền công khai.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đếm lượt bấm “Chia sẻ” như số người được giới thiệu | Một người có thể bấm nhiều lần hoặc không gửi gì; chỉ tiêu bị thổi phồng vì nhầm sự kiện giao diện với trạng thái người nhận | Tách mở bảng chia sẻ, tạo lời mời, truy cập, chấp nhận và kích hoạt; gán nguồn và khử trùng người nhận. Sai: “100 lượt sao chép = 100 người mới” → Đúng: “100 lượt sao chép, chưa biết số người nhận” |
| Ép mời trước khi người dùng nhận giá trị | Tối ưu đầu phễu khiến lời mời thiếu ngữ cảnh, người gửi chọn người bất kỳ và người nhận dễ thấy bị làm phiền | Đặt gợi ý tại công việc cần phối hợp; chỉ bắt buộc bước mời nếu công việc thật sự cần nhiều người và lý do đã rõ. Kiểm tra cả tỷ lệ từ chối và đóng góp sau mời |
| Mặc định link mở cho mọi người hoặc cấp quyền rộng nhất | Sự tiện của người gửi làm lộ dữ liệu của cả nhóm; người gửi có thể không có quyền mở rộng truy cập | Mặc định phạm vi hẹp, kiểm tra thẩm quyền, xem trước người nhận và quyền; hỗ trợ thu hồi, tránh nội dung nhạy cảm trong URL. Sai: mời làm một việc, mở cả dự án → Đúng: chỉ mở việc được giao |
| Đánh đồng chấp nhận với cộng tác | Người nhận có thể nhận lời vì lịch sự rồi không làm gì; nhóm tuyên bố có giá trị khi chỉ mới hoàn tất thủ tục | Định nghĩa hành động có ích độc lập, chỉ ghi khi thay đổi được lưu, rồi kiểm tra quay lại ở kỳ sau. Báo hai tỷ lệ chấp nhận và đóng góp riêng |
| Chỉ hỏi người gửi có hài lòng không | Người gửi thấy tiện nhưng người nhận phải đăng ký dài hoặc nhận quá nhiều tin; chi phí bị chuyển sang phía không được khảo sát | Cho cả hai bên thử nhiệm vụ thật, ghi thời gian tới giá trị và lý do bỏ dở; kiểm chứng thêm thành viên cũ, chủ dữ liệu và người quản trị chịu ảnh hưởng |
| Kết luận “càng đông càng tốt” | Nhóm lớn có thể nhiễu thông báo và phối hợp khó hơn; số thành viên không chứng minh hiệu ứng mạng | Phân tích theo quy mô và loại công việc, theo dõi hoàn tất việc cùng chi phí thông báo; tìm điểm bão hòa thay vì đặt mục tiêu thành viên vô điều kiện |
| Trả thưởng cho mọi chuyển đổi rồi gọi tất cả là tăng thêm | Bao gồm cả người vốn sẽ tham gia nên đánh giá thấp chi phí thu hút thực; chưa tính gian lận và chi phí phục vụ | Ước tính phần tăng thêm bằng so sánh phù hợp; chia toàn bộ chi phí chương trình cho phần tăng thêm trong cùng thời hạn, kèm độ bất định. Không thay mẫu số bằng toàn bộ người nhận thưởng |

## Bài thực hành

Bốn bài dưới đây độc lập; không cộng số liệu giữa các bài. Làm theo thứ tự từ nhận diện giá trị, xử lý biên, phân tích vòng mời đến quyết định tổng hợp.

### Bài 1. Chọn cơ chế và viết lời mời có giá trị

Một ứng dụng quản lý câu lạc bộ có ba nhu cầu: (a) thành viên giới thiệu công cụ cho chủ nhiệm một câu lạc bộ khác; (b) gửi lịch sinh hoạt công khai cho khách chỉ cần xem; (c) mời một người phụ trách xác nhận địa điểm riêng tư. Khách xem lịch không cần cập nhật nội dung; người phụ trách không cần thấy ngân sách hoặc danh sách thành viên.

**Đầu ra:** Lập bảng ba dòng, mỗi dòng gồm cơ chế, giá trị cho người gửi, giá trị cho người nhận và một dấu hiệu thành công. Viết thêm lời mời sau xác thực dài 2–3 câu cho nhu cầu (c), nêu rõ công việc, quyền và lựa chọn từ chối; không hứa phần thưởng.

### Bài 2. Xử lý link không còn dùng được

Một phiên bản hẹp chỉ mời theo tài khoản đã xác minh vào một đầu việc. Bốn lần mở link độc lập: (a) đúng tài khoản, lời mời đã bị thu hồi; (b) sai tài khoản, lời mời còn hạn; (c) đúng tài khoản, đã chấp nhận từ trước và quyền vẫn còn; (d) đúng tài khoản, lời mời còn hạn nhưng đầu việc đã bị xóa. Hệ thống có thể nhận lại cùng một yêu cầu vì trang được tải lại.

**Đầu ra:** Viết bảng xử lý đủ bốn trường hợp với quyền có được mở hay không, thông điệp/hành động tiếp theo và sự kiện không được ghi mới. Thêm một quy tắc tránh tạo quyền hoặc thông báo lặp khi nhận lại cùng yêu cầu. Không giả định người giữ link bất kỳ được phép xem nội dung.

### Bài 3. Phân rã vòng mời mà không tuyên bố nhân quả

Trong một cohort đã quan sát đủ cửa sổ, có 200 người nguồn đủ điều kiện; 50 người tạo lời mời hợp lệ; 100 người nhận mới phân biệt được gán duy nhất cho nguồn; 60 người chấp nhận; 30 người kích hoạt có giá trị. Các tập được nối đúng theo định nghĩa ở mục 6. Không có nhóm đối chứng, dữ liệu quay lại hoặc dữ liệu người nhận trở thành người gửi.

**Đầu ra:** Tính bốn thành phần của phép phân rã và số người mới được kích hoạt trên mỗi người nguồn; kiểm tra tích các thành phần. Viết hai kết luận chưa thể rút ra và một dữ liệu cần bổ sung cho mỗi kết luận.

### Bài 4. Có nên mở rộng luồng mời mới?

Nhóm Kế Hoạch Nhóm thử luồng mời theo đầu việc. Các workspace đủ điều kiện đã tạo đầu việc đầu tiên và được phân ngẫu nhiên ở cấp workspace. Đây là dữ liệu học tập đã chờ đủ cửa sổ bảy ngày; mỗi workspace chỉ xuất hiện trong một nhóm. Chưa có kết quả dài hạn.

Định nghĩa:

- “Có lời mời” là có ít nhất một lời mời được tạo hợp lệ.
- “Có người chấp nhận” là có ít nhất một người mới tham gia workspace qua lời mời đó, chưa yêu cầu đóng góp.
- “Có cộng tác có ích” là có ít nhất một cộng tác viên mới tự nhận hoặc cập nhật một đầu việc thực trong cửa sổ đo.
- Báo cáo làm phiền được tính theo workspace có ít nhất một báo cáo trong cùng cửa sổ, không phải tổng số lần báo cáo.

| Kết quả | Luồng hiện tại | Luồng theo đầu việc |
|---|---:|---:|
| Workspace được phân nhóm | 200 | 200 |
| Workspace có lời mời | 80 | 120 |
| Workspace có người chấp nhận | 56 | 72 |
| Workspace có cộng tác có ích | 40 | 44 |
| Workspace có báo cáo làm phiền | 2 | 8 |

Hãy thực hiện:

1. Tính tỷ lệ workspace có lời mời và có cộng tác có ích trên toàn bộ workspace được phân nhóm.
2. Tính tỷ lệ có người chấp nhận trong số workspace đã có lời mời. Chỉ số này cho biết gì, và không cho biết gì?
3. Tính thay đổi tuyệt đối của kết quả chính và tỷ lệ báo cáo làm phiền.
4. Nêu quyết định tạm thời, hai giả thuyết giải thích và dữ liệu cần tìm trước lần thử tiếp theo.
5. Viết một thay đổi sản phẩm tạo thêm giá trị cho người nhận thay vì chỉ tăng số lời mời.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án 4 bài thực hành</summary>

**Bài 1. Chọn cơ chế và viết lời mời**

| Nhu cầu | Cơ chế | Giá trị người gửi | Giá trị người nhận | Dấu hiệu thành công |
|---|---|---|---|---|
| (a) Chủ nhiệm khác tìm công cụ | Giới thiệu sản phẩm | Giúp một người có nhu cầu tìm giải pháp phù hợp | Thử được cách quản lý câu lạc bộ của chính mình | Người được giới thiệu thực hiện rồi lặp lại hành vi quản lý cốt lõi |
| (b) Khách xem lịch công khai | Chia sẻ | Không phải gửi lại lịch khi thay đổi | Xem đúng lịch để sắp xếp tham gia, không phải tạo tài khoản | Khách truy cập đúng phiên bản và tìm được giờ sinh hoạt |
| (c) Người phụ trách xác nhận địa điểm | Cộng tác | Biết việc đã có ai nhận và tiến độ hiện tại | Có đủ ngữ cảnh, phản hồi ngay tại việc cần làm | Người nhận tự nhận việc hoặc lưu cập nhật có ích, người tổ chức thấy kết quả |

Lời mời trên màn hình sau xác thực có thể là: “Linh mời bạn phụ trách xác nhận địa điểm cho buổi sinh hoạt; vui lòng phản hồi trước hạn ghi trong đầu việc. Bạn có thể xem, bình luận và cập nhật riêng đầu việc này, không được xem ngân sách hay danh sách thành viên. Bạn có thể chọn từ chối nếu không phù hợp.” Ba cơ chế khác nhau vì người nhận cần ba kết quả khác nhau; không nên bắt khách chỉ xem lịch đi qua luồng cộng tác riêng tư.

**Bài 2. Xử lý link không còn dùng được**

| Trường hợp | Mở quyền nội dung? | Thông điệp / hành động tiếp theo | Không ghi mới |
|---|---|---|---|
| (a) Lời mời bị thu hồi | Không cấp quyền từ lời mời này | Báo lời mời không còn dùng được, hướng dẫn liên hệ người mời nếu cần; không tự tái kích hoạt | `invitation_accepted`, `collaborative_action_completed` |
| (b) Sai tài khoản | Không | Đề nghị đổi tài khoản, không lộ nội dung hay địa chỉ nhận đầy đủ; kiểm tra lại sau khi đổi | `invitation_accepted`, `collaborative_action_completed` |
| (c) Đã chấp nhận, quyền vẫn còn | Có, sau khi kiểm tra quyền hiện tại | Báo đã tham gia và mở đúng đầu việc; lần mở lại không phải một chấp nhận mới | `invite_created`, `invitation_accepted`, `collaborative_action_completed` chỉ vì tải lại |
| (d) Đầu việc bị xóa | Không | Báo đối tượng không còn khả dụng, có hướng dẫn liên hệ người mời; không chuyển sang đối tượng khác | `invitation_accepted`, `collaborative_action_completed` |

Nhận diện cùng thao tác bằng mã yêu cầu duy nhất và chuyển trạng thái lời mời một lần; lần gửi lại trả trạng thái đã lưu thay vì tạo thêm quyền hay thông báo. Nhật ký lỗi hoặc lượt mở có thể được ghi nếu định nghĩa riêng, nhưng không đổi tên chúng thành chấp nhận hoặc đóng góp. Lý do là tính hợp lệ và quyền hiện tại, không phải việc sở hữu link, mới quyết định khả năng truy cập.

**Bài 3. Phân rã vòng mời**

- Tỷ lệ người nguồn tạo lời mời: 50/200 = 25%.
- Số người nhận mới trên mỗi người gửi: 100/50 = 2; đây là số lượng bình quân, không phải một tỷ lệ phần trăm.
- Tỷ lệ chấp nhận: 60/100 = 60%.
- Tỷ lệ kích hoạt sau chấp nhận: 30/60 = 50%.
- Kết quả: 30/200 = 0,15 người nhận mới kích hoạt trên mỗi người nguồn. Kiểm tra: 0,25 × 2 × 0,60 × 0,50 = 0,15.

Chưa thể nói cả 30 lượt kích hoạt **do** lời mời tạo ra vì không biết người nào vốn sẽ tự đến; cần so sánh đối chứng có thiết kế phù hợp để ước tính phần tăng thêm. Cũng chưa thể nói vòng lặp tự duy trì vì 0,15 chỉ mô tả lượt đầu, không cho biết người nhận có giữ chân và trở thành người gửi tiếp hay không; cần theo dõi cohort qua các vòng, chu kỳ hoàn tất và chi phí phục vụ. Phép nhân đúng là kiểm tra nhất quán dữ liệu, không thay thế bằng chứng nhân quả.

**Bài 4. Có nên mở rộng luồng mời mới?**

**Tỷ lệ tạo lời mời:** luồng hiện tại là 80/200 = 40%; luồng mới là 120/200 = 60%, tăng 20 điểm phần trăm.

**Kết quả chính:** luồng hiện tại là 40/200 = 20%; luồng mới là 44/200 = 22%, tăng 2 điểm phần trăm, tương đương tăng tương đối 10%. Đây mới là chênh lệch quan sát trong mẫu, chưa đủ để khẳng định tác động đáng tin cậy hoặc đáng đầu tư.

**Chấp nhận trong số workspace đã mời:** 56/80 = 70% ở luồng hiện tại, 72/120 = 60% ở luồng mới. Tỷ lệ giảm có thể gợi ý phần lời mời tăng thêm kém phù hợp, nhưng không chứng minh điều đó. Luồng mới có thể đưa thêm các workspace khác trước vào bước mời, nên thành phần mẫu điều kiện đã thay đổi. Chỉ số này cũng không phải tỷ lệ từng người nhận chấp nhận, vì đơn vị đếm là workspace.

**Báo cáo làm phiền:** 2/200 = 1% so với 8/200 = 4%, tăng 3 điểm phần trăm. Chưa có ngưỡng an toàn được cung cấp trong đề, vì vậy không thể khẳng định đã vi phạm một ngưỡng cụ thể. Tuy nhiên, đây là tín hiệu cần điều tra trước khi mở rộng.

Một quyết định tạm thời hợp lý là **chưa mở rộng toàn bộ** chỉ dựa trên mức tăng lời mời. Cần xem độ bất định của chênh lệch kết quả chính, nội dung báo cáo, quy mô nhóm, loại nhiệm vụ và ảnh hưởng chéo giữa các workspace. Không có số liệu cá nhân trong đề để tự suy diễn chính xác nguyên nhân.

Hai giả thuyết có thể kiểm chứng:

- Điểm mời mới khiến người tổ chức mời sớm khi đầu việc chưa đủ ngữ cảnh. Kiểm tra chất lượng mô tả và quan sát người nhận giải thích lại việc mình cần làm.
- Quyền hoặc kỳ vọng trong lời mời chưa rõ, khiến người nhận chấp nhận nhưng không đóng góp. Kiểm tra luồng nhận lời mời, lỗi quyền và lý do từ chối hoặc bỏ dở.

Một thay đổi phù hợp là thêm bước xem trước lời mời với phần việc, quyền và kỳ vọng được nêu rõ, đồng thời cho người nhận vào đúng đầu việc sau khi xác thực. Lần thử tiếp theo vẫn cần đo hành động có ích và báo cáo làm phiền, không chỉ đo tỷ lệ bấm nút.

</details>

## Câu hỏi tự kiểm tra

1. Một bản kế hoạch được chia sẻ cho khách xem thành công nhưng không tạo tài khoản mới. Có nhất thiết phải xem đó là thất bại tăng trưởng không? Vì sao?
2. Số thành viên trung bình mỗi nhóm tăng có đủ để kết luận sản phẩm có hiệu ứng mạng không?
3. Vì sao “cộng tác viên mới của workspace” và “người dùng mới của sản phẩm” cần hai định nghĩa riêng?
4. Khi thử một điểm vào mời mới, tại sao không chỉ đánh giá kết quả chính trên những workspace đã tạo lời mời?
5. Nếu người nhận đã chấp nhận nhưng quyền bị thu hồi sau đó, việc lời mời từng hợp lệ có cho phép họ tiếp tục xem nội dung không?
6. Nếu một chương trình có chi phí thưởng dương nhưng chưa chứng minh được có người dùng tăng thêm, có thể báo chi phí thu hút tăng thêm bằng 0 không?

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. **Không nhất thiết.** Nếu mục tiêu là giúp khách xem đúng lịch hoặc xác nhận thông tin, hoàn tất công việc đó đã là giá trị chia sẻ. Tạo tài khoản chỉ phù hợp khi cần cho công việc hoặc bảo vệ dữ liệu; không nên đổi mục tiêu sau khi đo để gọi một trải nghiệm hữu ích là thất bại.
2. **Chưa đủ.** Thành viên tăng có thể chỉ do lời mời được đặt nổi bật hơn, trong khi nhiễu và chi phí cũng tăng. Cần kiểm chứng giá trị người dùng nhận được có cải thiện khi có thêm người phù hợp hay không, theo quy mô và loại công việc, chứ không chỉ đếm số người.
3. **Hai khái niệm trả lời hai câu hỏi khác nhau.** Người có tài khoản cũ lần đầu vào một workspace có thể làm tăng cộng tác ở đó nhưng không làm tăng tổng người dùng mới của sản phẩm. Trộn hai nhóm sẽ thổi phồng kết quả thu hút và khiến quyết định kênh sai lệch.
4. **Vì việc tạo lời mời cũng chịu tác động của thiết kế.** Chỉ giữ workspace đã mời là chọn nhóm sau khi can thiệp, làm mất tác động lên quyết định bắt đầu mời và có thể thay đổi thành phần so sánh. Kết quả chính cần bám toàn bộ workspace đủ điều kiện đã phân nhóm; phễu có điều kiện chỉ giúp chẩn đoán.
5. **Không.** Quyền phải được kiểm tra theo trạng thái hiện tại trên mỗi yêu cầu nội dung; lời mời từng hợp lệ không phải giấy phép vĩnh viễn. Thu hồi chặn truy cập tiếp theo nhưng không bảo đảm xóa được thứ người đó đã xem hoặc lưu trước đó.
6. **Không.** Chi phí dương không biến mất chỉ vì phần tăng thêm chưa được chứng minh. Nếu phần tăng thêm bằng 0 thì phép chia không xác định, không phải bằng 0; nếu ước lượng còn bất định thì báo chi phí thực, độ bất định và giới hạn tính toán thay vì đưa ra một đơn giá chắc chắn.

</details>

## Checklist nghiệm thu

- [ ] Nêu được công việc, lợi ích và chi phí của người gửi, người nhận cùng những bên bị ảnh hưởng; không chỉ nêu mục tiêu tăng tài khoản.
- [ ] Chọn rõ giới thiệu, chia sẻ hay cộng tác; định nghĩa được đối tượng được chuyển đi và hành động giá trị tương ứng cho người nhận.
- [ ] Lời mời hiển thị đúng người nhận, phạm vi quyền và tác động chi phí nếu có; kiểm tra được người gửi có thẩm quyền cấp quyền đó.
- [ ] Kiểm tra màn hình trước xác thực không lộ nội dung nhạy cảm; sau xác thực đưa người nhận về đúng đối tượng thay vì trang chủ trống.
- [ ] Thử đủ sai tài khoản, hết hạn, bị thu hồi, đối tượng bị xóa và chấp nhận lặp; không nhánh nào vô tình cấp quyền hoặc khôi phục quyền cũ.
- [ ] Có cách từ chối, rời đi, thu hồi và dừng nhắc rõ ràng; yêu cầu gửi lại không tạo thêm quyền, sự kiện nghiệp vụ hoặc thông báo trùng.
- [ ] Sự kiện ghi theo trạng thái lưu thành công; không suy ra đã gửi từ sao chép link, hay suy ra đóng góp từ chấp nhận; log không chứa danh bạ hoặc nội dung công việc thô.
- [ ] Chốt đơn vị đếm, mẫu số, gán nguồn duy nhất và cửa sổ quan sát; phân biệt mới với workspace và mới với sản phẩm trước khi lập báo cáo.
- [ ] Kế hoạch thử nghiệm xác định đơn vị phân nhóm, ảnh hưởng chéo, cỡ mẫu, độ bất định, kết quả chính và giới hạn an toàn trước khi chạy; kết quả chính không lọc theo hành vi mời sau phân nhóm.
- [ ] Quyết định mở rộng xét giá trị kỳ sau, toàn bộ chi phí trên phần tăng thêm và báo cáo làm phiền; có người chịu trách nhiệm theo dõi cùng cách tắt tính năng khi vượt giới hạn hoặc phát hiện truy cập trái quyền.

## Kết luận

Giới thiệu giúp người khác tìm đến sản phẩm; chia sẻ đưa một đối tượng có ích đến người cần; cộng tác tạo ra kết quả chung. Ba cơ chế chỉ hỗ trợ tăng trưởng bền vững khi mỗi người tham gia hiểu và nhận được giá trị tương xứng với công sức, dữ liệu và quyền họ trao đi.

Vai trò của PM là nối vấn đề người dùng với giả thuyết, thiết kế và bằng chứng: mời ai vào việc gì, họ nhận được lợi ích nào, quyền được kiểm soát ra sao, hành động nào chứng tỏ có giá trị và phần cải thiện nào thực sự do cơ chế mới tạo ra. Khi các câu trả lời đó rõ ràng, nhóm mới có cơ sở ưu tiên, ra mắt và mở rộng thay vì chỉ làm cho lời mời xuất hiện nhiều hơn.

## Tài liệu tham khảo

1. [Slack Help — Invite new members to your workspace](https://slack.com/help/articles/201330256-Invite-new-members-to-your-workspace). Tra cứu một luồng mời cộng tác thực tế và các điều kiện gửi lời mời; dùng để đối chiếu trải nghiệm, không sao chép chính sách của Slack thành yêu cầu cho mọi sản phẩm.
2. [Google Drive Help — Share and manage access to files and folders](https://support.google.com/drive/answer/7166529). Tra cứu cách phân biệt quyền xem, bình luận, chỉnh sửa và phạm vi truy cập khi chia sẻ một đối tượng có giá trị.
3. [Microsoft Research — Patterns of Trustworthy Experimentation: Pre-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-pre-experiment-stage/). Tra cứu các kiểm tra trước thử nghiệm, đặc biệt ảnh hưởng giữa người dùng và cộng tác viên khi chọn đơn vị phân nhóm.
