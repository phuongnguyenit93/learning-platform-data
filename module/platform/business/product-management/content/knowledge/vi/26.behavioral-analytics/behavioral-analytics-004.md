# Phân tích activation và thời gian đạt giá trị đầu tiên

> **Trọng tâm bài học:** Đo activation và thời gian đạt giá trị đầu tiên bằng kết quả thật mà người dùng nhận được, không thay thế bằng việc đi hết onboarding. **Nguyên tắc cốt lõi:** Giữ nhất quán đơn vị phân tích, mẫu số và cửa sổ quan sát; luôn báo cáo người chưa đạt giá trị và kiểm chứng giả thuyết trước khi quy kết tác động cho một tính năng.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Xây dựng định nghĩa activation gắn với công việc của người dùng, thay vì chọn một cú nhấp thuận tiện để đo.
- Tính tỷ lệ activation và tỷ lệ đạt giá trị theo cùng một cohort, một mẫu số và một cửa sổ quan sát.
- Diễn giải TTFV cùng tỷ lệ chưa đạt giá trị, thay vì chỉ báo cáo thời gian của người thành công.
- Phân biệt một tín hiệu dự báo retention với bằng chứng về quan hệ nhân quả.
- Chuyển phân tích hành vi thành giả thuyết, thử nghiệm và quyết định sản phẩm.

Một người dùng hoàn tất đăng ký chưa chắc đã nhận được lợi ích từ sản phẩm. Họ có thể đã đi qua mọi màn hình hướng dẫn nhưng vẫn chưa giải quyết được công việc ban đầu. Phân tích activation và thời gian đạt giá trị đầu tiên giúp Product Manager tìm khoảng cách giữa **bắt đầu dùng** và **nhận được giá trị**, xác định điểm nghẽn và ưu tiên cải tiến có khả năng tạo ra việc sử dụng bền vững.

Trong quản lý sản phẩm, mục tiêu không phải làm cho một biểu đồ onboarding đẹp hơn. Mục tiêu là kiểm chứng giả thuyết về giá trị, chọn đúng vấn đề cần xử lý, rồi dùng dữ liệu để điều chỉnh tính năng, lộ trình và cách ra mắt.

## 1. Phân biệt các mốc trong hành trình nhận giá trị

### 1.1. Hoàn tất onboarding, giá trị đầu tiên và activation

| Khái niệm | Câu hỏi cần trả lời | Ví dụ trong sản phẩm quản lý công việc nhóm |
|---|---|---|
| Hoàn tất onboarding | Người dùng đã đi hết quy trình hướng dẫn chưa? | Điền tên nhóm, chọn vai trò, đóng màn hình giới thiệu |
| Giá trị đầu tiên | Sản phẩm lần đầu giúp họ đạt một kết quả có ý nghĩa khi nào? | Một công việc thật được hoàn thành và kết quả được đồng đội khác xem |
| Activation | Đơn vị sử dụng đã thực hiện hành vi ban đầu nào cho thấy giá trị cốt lõi đang được thiết lập? | Nhóm trải nghiệm kết quả chia sẻ và sử dụng quy trình trên nhiều công việc, nhiều ngày |
| Retention | Sau đó họ có quay lại tiếp tục nhận giá trị không? | Nhóm tiếp tục hoàn thành công việc thật trong tuần thứ tư |

Activation là một **định nghĩa vận hành cần được kiểm chứng**. Có sản phẩm dùng chính sự kiện giá trị đầu tiên làm mốc activation. Có sản phẩm cần một tổ hợp hành vi mạnh hơn. Không tồn tại một số lượng thao tác hay số ngày đúng cho mọi sản phẩm.

Một ứng dụng tra cứu có thể cung cấp giá trị ngay trong lần tìm kiếm đầu tiên. Một công cụ cộng tác có thể cần thêm thành viên, dữ liệu thật và một chu trình phối hợp. Một sản phẩm hỗ trợ lập kế hoạch dài hạn có thể cần nhiều ngày mới tạo được kết quả đáng tin cậy. Vì vậy, không so sánh trực tiếp activation giữa các sản phẩm nếu định nghĩa khác nhau.

### 1.2. TTFV đo khoảng thời gian nào?

**Time to First Value, viết tắt TTFV**, là thời gian từ mốc bắt đầu đã xác định đến lần đầu đạt sự kiện giá trị hợp lệ:

```text
TTFV = thời điểm giá trị đầu tiên hợp lệ - thời điểm bắt đầu
```

TTFV khác với:

- Thời gian hoàn tất đăng ký.
- Thời gian từ màn hình cuối onboarding đến lần nhấn nút đầu tiên.
- Tổng số phút tương tác thực sự trong ứng dụng.
- Thời gian đạt tiêu chí activation, nếu activation yêu cầu nhiều hơn giá trị đầu tiên.

TTFV theo thời gian trôi qua bao gồm cả lúc người dùng chờ đồng đội, chờ nhập dữ liệu hoặc tạm rời sản phẩm. Đây có thể chính là trải nghiệm mà sản phẩm cần cải thiện. Nếu muốn đo riêng thời gian thao tác chủ động, hãy tạo một chỉ số khác và ghi rõ cách tính, không âm thầm thay thế TTFV.

### 1.3. Chọn đúng đơn vị phân tích

Đơn vị có thể là người dùng, tài khoản, nhóm, workspace hoặc doanh nghiệp. Chọn đơn vị phản ánh nơi giá trị phát sinh và giữ nhất quán từ mẫu số đến kết quả.

Ví dụ, nếu giá trị nằm ở phối hợp nhóm, lấy số người đăng ký làm mẫu số nhưng lấy số workspace có kết quả làm tử số sẽ tạo một tỷ lệ không có nghĩa rõ ràng. Với sản phẩm nhóm, nên đo activation ở cấp workspace và phân tích thêm hành vi theo vai trò thành viên.

Một người có thể thuộc nhiều workspace. Khi đó, không diễn giải 100 workspace activated thành 100 người dùng activated. Với thử nghiệm, sự liên kết giữa các workspace của cùng một doanh nghiệp cũng có thể ảnh hưởng đến cách phân nhóm và ước lượng độ bất định.

## 2. Xây dựng một giả thuyết activation có thể kiểm chứng

Bắt đầu bằng chuỗi lập luận:

```mermaid
flowchart TD
    A["Công việc người dùng muốn làm"] --> B["Kết quả có ý nghĩa với người dùng"]
    B --> C["Hành vi quan sát phản ánh kết quả"]
    C --> D["Đặc tả giá trị đầu tiên và activation"]
    D --> E["Đo cohort đủ thời gian và giữ mẫu số"]
    E --> F{"Dữ liệu và định nghĩa hợp lệ?"}
    F -->|Không| G["Sửa ghi nhận hoặc định nghĩa có phiên bản"]
    G --> D
    F -->|Có| H["Kiểm tra liên hệ với retention"]
    H --> I["Thử nghiệm gỡ trở ngại nhận giá trị"]
    I --> J["Quyết định triển khai theo chỉ số và rủi ro"]
```

Sơ đồ phân biệt kiểm chứng chất lượng đo lường với kiểm chứng tác động sản phẩm: dữ liệu hợp lệ mới cho phép diễn giải liên hệ, còn liên hệ với retention chưa thay thế được thử nghiệm can thiệp.

Không nên bắt đầu bằng câu hỏi “Sự kiện nào có sẵn trong hệ thống theo dõi?”. Sự kiện dễ lấy dữ liệu chưa chắc phản ánh giá trị.

### Ví dụ xuyên suốt: công cụ quản lý công việc nhóm

Toàn bộ dữ kiện và số liệu trong ví dụ dưới đây là **giả định phục vụ học tập**, không phải benchmark hay kết quả của một sản phẩm thực tế.

Người dùng mục tiêu là nhóm nhỏ muốn giảm việc hỏi nhau “xong chưa?” và biết kết quả công việc ở một nơi chung. Giả thuyết sản phẩm là: khi nhóm phối hợp được trên công việc thật, họ sẽ có lý do tiếp tục dùng sản phẩm.

Định nghĩa đo lường ban đầu:

| Thành phần | Quy ước trong ví dụ |
|---|---|
| Đơn vị phân tích | Workspace mới đủ điều kiện |
| Mốc bắt đầu `t0` | Thời điểm workspace được tạo thành công |
| Điều kiện đủ | Workspace thật, không phải nội bộ, tài khoản thử tự động hoặc dữ liệu trình diễn; quy tắc được xác lập trước |
| Giá trị đầu tiên | Một công việc thật được hoàn thành, sau đó kết quả được một thành viên thật khác xem trong cùng workspace |
| Activation trong 7 ngày | Đã đạt giá trị đầu tiên, có ít nhất 3 công việc thật khác nhau hoàn thành trên ít nhất 2 ngày lịch hoàn thành, và có ít nhất 2 thành viên thật hoạt động trong 7 ngày đầu |
| Kết quả tiếp theo để kiểm chứng | Workspace có tiếp tục hoàn thành công việc thật trong tuần thứ tư không? |

Quy định rõ “ngày sử dụng” theo múi giờ nào; trong ví dụ, dùng múi giờ workspace ghi nhận tại lúc bắt đầu. Cửa sổ 7 ngày vẫn là 168 giờ trôi qua kể từ `t0`, không phải phép đếm ngày lịch. Hai khái niệm này không được dùng thay nhau.

Để tái tạo được `activation_v1`, ngày sử dụng trong tiêu chí trên là ngày có lần hoàn thành hợp lệ đầu tiên của một công việc thật; một `task_id` chỉ được tính một lần dù mở lại rồi hoàn thành tiếp. Thành viên hoạt động là người thật có ít nhất một sự kiện hợp lệ `task_created`, `task_completed` hoặc `result_viewed` trong cửa sổ; không tính tài khoản hệ thống. Thời điểm activation là thời điểm sớm nhất mà tất cả điều kiện cùng được thỏa, không mặc định bằng thời điểm công việc thứ ba hoàn thành nếu giá trị đầu tiên xuất hiện muộn hơn.

Định nghĩa giá trị đầu tiên phải loại công việc mẫu và lượt xem của chính người hoàn thành. Nếu không, một thao tác tự động tạo dữ liệu mẫu có thể làm chỉ số tăng dù nhóm chưa nhận được giá trị cộng tác.

Các ngưỡng “3 công việc”, “2 ngày”, “7 ngày” ở đây là giả thuyết. Nhóm sản phẩm cần xem chúng có phù hợp với tần suất công việc tự nhiên và có liên hệ ổn định với giá trị về sau hay không. Không chọn ngưỡng chỉ vì nó tạo ra tỷ lệ đẹp.

### Tiêu chí của một định nghĩa tốt

- **Có ý nghĩa với người dùng:** mô tả một kết quả chứ không chỉ việc hoàn tất thủ tục.
- **Quan sát được:** dữ liệu đủ để phân biệt thực hiện thật, trình diễn và lỗi ghi nhận.
- **Có thể tác động:** đội sản phẩm có khả năng giảm trở ngại để người dùng đạt mốc đó.
- **Đủ sớm:** có ích cho việc ra quyết định trước khi phải chờ nhiều tháng.
- **Không chứa kết quả tương lai:** không lấy “còn dùng ở ngày 30” làm một phần định nghĩa activation ngày 7 rồi tuyên bố activation dự báo retention ngày 30.
- **Không ép mọi phân khúc vào cùng một thước đo:** người dùng cá nhân và nhóm doanh nghiệp có thể nhận giá trị theo các cơ chế khác nhau.

Nếu chưa chắc về giá trị đầu tiên, có thể theo dõi một số mốc ứng viên song song. Chọn một định nghĩa làm chỉ số chính cho giai đoạn hiện tại, ghi phiên bản và thời điểm áp dụng. Không sửa định nghĩa sau mỗi lần kết quả không như mong muốn.

## 3. Thiết kế dữ liệu để đo đúng trải nghiệm

### 3.1. Tách sự kiện gốc và chỉ số suy ra

| Sự kiện hoặc bản ghi | Điều cần thể hiện | Rủi ro nếu chỉ đếm tên sự kiện |
|---|---|---|
| `workspace_created` | Workspace được tạo thành công | Tính cả lần tạo lỗi hoặc tạo lại |
| `task_created` | Công việc thật đã được lưu | Tính dữ liệu mẫu như nhu cầu thật |
| `member_joined` | Thành viên thật đã tham gia | Nhầm gửi lời mời với người nhận đã tham gia |
| `task_completed` | Công việc thật chuyển sang hoàn thành | Đếm nhiều lần khi bật, tắt trạng thái |
| `result_viewed` | Thành viên khác thực sự mở kết quả hợp lệ | Đếm lần tải trước hoặc lượt xem của chính tác giả |
| `first_value_qualified` | Mốc suy ra khi thỏa điều kiện giá trị đầu tiên | Tin một tín hiệu client gửi mà không kiểm chứng điều kiện |
| `activation_achieved` | Mốc suy ra khi đủ bộ tiêu chí activation | Tính sai số người, số ngày hoặc phiên bản định nghĩa |

Sự kiện `first_value_qualified` và `activation_achieved` có thể được tạo bởi một bước xử lý dữ liệu đáng tin cậy, thay vì ứng dụng tự quyết định. Cần lưu liên kết đến các sự kiện gốc để giải thích được vì sao một workspace được tính là đạt mốc.

Không nhất thiết phải có một sự kiện tên “first value” trong ứng dụng. Có thể suy ra từ dữ liệu nghiệp vụ nếu dữ liệu đó đủ chính xác và có thời gian rõ ràng.

### 3.2. Thuộc tính tối thiểu

Với mỗi sự kiện quan trọng, nên có:

- Mã sự kiện để loại bản ghi trùng.
- Mã workspace và mã tác nhân ổn định.
- Thời điểm sự kiện thực sự xảy ra và thời điểm hệ thống nhận được.
- Mã đối tượng nghiệp vụ, chẳng hạn công việc hoặc kết quả.
- Dấu hiệu dữ liệu thật, dữ liệu mẫu, nội bộ hoặc tự động.
- Phiên bản định nghĩa, phiên bản ứng dụng hoặc nguồn dữ liệu khi cần chẩn đoán.

Chỉ thu thập thuộc tính cần thiết. Thường không cần nội dung công việc, tên cá nhân hay văn bản người dùng nhập để tính activation. Phân quyền và thời hạn lưu trữ phải tương xứng với mục đích phân tích.

### 3.3. Những lỗi làm TTFV sai nghiêm trọng

1. **Nhầm thời gian nhận với thời gian xảy ra:** sự kiện gửi muộn làm trải nghiệm có vẻ chậm hơn thực tế.
2. **Đồng hồ thiết bị sai:** có thể tạo TTFV âm hoặc trật tự sự kiện vô lý. Cần quy tắc xử lý, không tự đưa giá trị âm về 0.
3. **Nhập lịch sử:** dữ liệu công việc cũ được nhập vào workspace mới không đồng nghĩa người dùng vừa trải nghiệm giá trị trong sản phẩm.
4. **Gộp định danh sai:** hành vi của hai người bị gộp hoặc hành vi ẩn danh không được nối với tài khoản đúng.
5. **Đếm lại một kết quả:** thử lại yêu cầu mạng hoặc cập nhật trạng thái tạo nhiều bản ghi cho cùng một kết quả.
6. **Thay đổi phạm vi đo:** phiên bản mới ghi thêm sự kiện nhưng phiên bản cũ không có, khiến xu hướng giống một cải tiến sản phẩm giả.

Theo dõi tỷ lệ thiếu định danh, sự kiện trùng, sự kiện đến muộn và các chuỗi thời gian không hợp lệ. Một biến động chỉ số bất thường cần được đối chiếu với chất lượng dữ liệu trước khi đưa vào lộ trình sản phẩm.

## 4. Cố định cohort, mẫu số và cửa sổ quan sát

### 4.1. Cohort phải được xác định từ mốc bắt đầu

Ví dụ: tất cả workspace đủ điều kiện được tạo trong một tuần. Mỗi workspace xuất hiện một lần trong cohort và được theo dõi từ `t0` của chính nó.

Không lấy “workspace đã có hoạt động trong tuần này” làm mẫu số cho activation của workspace mới. Cách đó có thể loại chính những workspace đăng ký xong rồi bỏ đi.

Tương tự, workspace đóng tài khoản trước khi đạt giá trị không tự động biến mất khỏi mẫu số. Đây thường là một kết quả quan trọng của trải nghiệm ban đầu. Chỉ loại bản ghi theo quy tắc đủ điều kiện đã thống nhất, chẳng hạn tài khoản kiểm thử được nhận diện đáng tin cậy.

### 4.2. Cửa sổ phải nhất quán

Trong bài này, “trong 7 ngày đầu” được định nghĩa bằng khoảng:

```text
[t0, t0 + 7 ngày)
```

Mốc đầu được tính, mốc cuối không được tính. Tương tự, “trong 24 giờ” nghĩa là thời gian nhỏ hơn 24 giờ. Sự kiện đúng tại giờ thứ 24 không thuộc chỉ số dưới 24 giờ nhưng vẫn có thể thuộc chỉ số 7 ngày.

Đây là một quy ước để xử lý biên nhất quán. Điều quan trọng là đặc tả, truy vấn và dashboard dùng cùng quy ước.

### 4.3. Chỉ so sánh các cohort đã đủ thời gian

Nếu đo activation 7 ngày, một workspace mới được tạo hôm qua chưa có đủ cơ hội như workspace được tạo từ hai tuần trước. Có hai cách trình bày phù hợp:

- **Báo cáo cửa sổ cố định:** chỉ dùng cohort mà tất cả đơn vị đã đủ 7 ngày quan sát.
- **Phân tích thời gian đến sự kiện:** đưa thời gian theo dõi khác nhau vào mô hình và thể hiện rõ các quan sát chưa hoàn tất.

Với dashboard vận hành thông thường, báo cáo cửa sổ cố định thường dễ hiểu hơn. Gắn nhãn cohort chưa đủ thời gian thay vì công bố tỷ lệ thấp như kết quả cuối cùng.

Cũng cần tính độ trễ dữ liệu. Đủ 7 ngày theo đồng hồ chưa chắc hệ thống đã nhận đủ sự kiện. Ghi rõ dữ liệu đã đầy đủ đến thời điểm nào và dữ liệu được chốt lúc nào.

## 5. Bộ chỉ số nên đọc cùng nhau

Gọi:

- `N` là số workspace đủ điều kiện trong cohort đã đủ thời gian quan sát.
- `W` là cửa sổ quan sát.
- `F(W)` là số workspace có giá trị đầu tiên trước `t0 + W`.
- `A(W)` là số workspace đạt tiêu chí activation trước `t0 + W`.

Khi đó:

```text
Tỷ lệ đạt giá trị trong W = F(W) / N
Tỷ lệ activation trong W = A(W) / N
```

Trong ví dụ, activation có yêu cầu đã đạt giá trị đầu tiên, nên `A(W) ≤ F(W)` với cùng cửa sổ và cùng cohort. Nếu dữ liệu cho kết quả ngược lại, cần kiểm tra định nghĩa hoặc dữ liệu.

### 5.1. Tỷ lệ và tốc độ trả lời hai câu hỏi khác nhau

- Tỷ lệ đạt giá trị cho biết **bao nhiêu** workspace nhận được giá trị trong một khoảng thời gian.
- TTFV cho biết **mất bao lâu** để đạt giá trị, với cách xử lý rõ ràng cho các workspace chưa đạt.

Một bộ báo cáo thực dụng có thể gồm:

| Chỉ số | Mục đích |
|---|---|
| Tỷ lệ đạt giá trị dưới 24 giờ | Quan sát khả năng cung cấp giá trị sớm |
| Tỷ lệ đạt giá trị trong 7 ngày | Quan sát độ bao phủ giá trị sau một chu kỳ hợp lý |
| Activation 7 ngày | Quan sát việc thiết lập hành vi cốt lõi |
| Trung vị TTFV trong nhóm đã đạt giá trị trong 7 ngày | Hiểu trải nghiệm của những người đã thành công trong cửa sổ đó |
| Đường tích lũy tỷ lệ đạt giá trị theo thời gian | Xem đồng thời độ bao phủ và tốc độ |
| Retention ở cửa sổ muộn hơn | Kiểm chứng ý nghĩa dài hơn của mốc ban đầu |

Không cần dùng đúng các cửa sổ trên cho mọi sản phẩm. Hãy chọn theo chu kỳ giá trị của sản phẩm và giữ ổn định khi so sánh.

### 5.2. Cạm bẫy trung vị của người thành công

Giả sử có 100 workspace, nhưng chỉ 20 workspace đạt giá trị trong 7 ngày. Trung vị TTFV của 20 workspace đó là 15 phút.

Nói “người dùng đạt giá trị sau 15 phút” sẽ che khuất 80 workspace còn lại. Cách diễn đạt đúng là:

> Trong 7 ngày đầu, 20% workspace đạt giá trị. Trong nhóm đạt giá trị đó, trung vị TTFV là 15 phút.

Nếu chỉ còn những người có kỹ năng hoặc động lực rất cao vượt qua được onboarding, trung vị của người thành công thậm chí có thể giảm trong lúc sản phẩm đang phục vụ ít người hơn.

Phải ghi rõ điều kiện của phân vị. “P90 trong nhóm đạt giá trị trong 7 ngày” khác với “P90 của toàn bộ cohort”. Nếu mới 60% cohort đạt giá trị trong 7 ngày, chưa thể xác định P90 TTFV của toàn cohort trong cửa sổ này.

### 5.3. Người chưa đạt giá trị là quan sát chưa hoàn tất

Một workspace chưa có giá trị ở ngày thứ 7 có thể đạt ở ngày thứ 10, hoặc không bao giờ đạt. Không được tự gán TTFV bằng 0, xóa khỏi cohort, hay nói TTFV thực tế bằng 7 ngày.

Trong phân tích thời gian đến sự kiện, trường hợp chưa thấy sự kiện trong khoảng theo dõi được gọi là **kiểm duyệt phải**: ta chỉ biết một cận dưới cho thời gian đến giá trị, chưa biết thời điểm cuối cùng. Với cửa sổ nửa mở trong bài, mốc chưa quan sát có thể nằm tại hoặc sau biên phải.

Đường tích lũy có dạng:

```text
Tỷ lệ tích lũy tại t = P(TTFV < t)
```

Ở đây giữ quy ước đầu đóng cuối mở của dashboard; nếu công cụ dùng hàm phân phối với dấu “nhỏ hơn hoặc bằng”, cần thống nhất lại cách tính sự kiện đúng tại mốc trước khi đối chiếu số liệu.

Với cohort có đủ cùng một khoảng theo dõi và dữ liệu đầy đủ, có thể tính tỷ lệ tích lũy trực tiếp. Với thời gian theo dõi khác nhau, có thể dùng phương pháp phân tích sống còn như Kaplan–Meier, nhưng cần kiểm tra giả định về cơ chế kết thúc quan sát. Người rời sản phẩm vì thất vọng không đơn giản là một quan sát bị mất ngẫu nhiên.

Nếu xóa tài khoản làm việc đạt giá trị không còn khả thi, đó có thể là một biến cố cạnh tranh cần được xử lý riêng. Không tự coi mọi trường hợp rời sản phẩm là kiểm duyệt không có thông tin.

Trong báo cáo sản phẩm, sự minh bạch thường quan trọng hơn kỹ thuật phức tạp: nêu số chưa đạt, thời gian theo dõi và giới hạn kết luận.

## 6. Ví dụ hoàn chỉnh: từ định nghĩa đến quyết định activation

Hai cohort giả định A và B có cùng định nghĩa. Mỗi cohort gồm 500 workspace và đều đã có đủ 28 ngày theo dõi. Vì vậy, có thể đọc các chỉ số 7 ngày cũng như kết quả tuần thứ tư mà không lẫn cohort chưa trưởng thành.

| Chỉ số | Cohort A | Cohort B | Gộp hai cohort |
|---|---:|---:|---:|
| Workspace đủ điều kiện | 500 | 500 | 1.000 |
| Đạt giá trị dưới 24 giờ | 150 | 200 | 350 |
| Đạt giá trị trong 7 ngày | 300 | 350 | 650 |
| Activated trong 7 ngày | 240 | 280 | 520 |
| Trung vị TTFV của nhóm đạt giá trị trong 7 ngày | 18 giờ | 22 giờ | Không suy ra được từ hai trung vị |

Các phép tính:

- Tỷ lệ đạt giá trị dưới 24 giờ: A là `150 / 500 = 30%`, B là `200 / 500 = 40%`.
- Tỷ lệ đạt giá trị trong 7 ngày: A là `60%`, B là `70%`; chênh lệch **10 điểm phần trăm**, tương đương tăng tương đối khoảng `16,7%` so với A.
- Activation 7 ngày: A là `48%`, B là `56%`; chênh lệch **8 điểm phần trăm**.
- Tỷ lệ đạt giá trị 7 ngày của cohort gộp là `650 / 1.000 = 65%`.
- Activation 7 ngày của cohort gộp là `520 / 1.000 = 52%`.

B có nhiều workspace đạt giá trị hơn, nhưng trung vị TTFV trong nhóm thành công tăng từ 18 lên 22 giờ. Chưa thể kết luận trải nghiệm của B kém hơn. B có thể đã giúp thêm các workspace vốn khó thành công và cần nhiều thời gian hơn. Cũng có thể có một điểm chậm mới. Cần xem đường tích lũy theo thời gian và thành phần cohort để phân biệt.

Không lấy trung bình của 18 giờ và 22 giờ để gọi là trung vị TTFV của 650 workspace đã đạt giá trị. Muốn có trung vị gộp, cần phân phối thời gian ở cấp workspace hoặc dữ liệu tổng hợp đủ chi tiết.

Hai cohort quan sát không phải bằng chứng rằng một thay đổi sản phẩm gây ra kết quả. Khác biệt có thể đến từ kênh thu hút, quy mô nhóm, mùa vụ, hỗ trợ trực tiếp hoặc cách ghi nhận sự kiện.

### Kiểm chứng liên hệ với retention trên cùng tập dữ liệu

Giả sử với chính 1.000 workspace này, retention tuần thứ tư được định nghĩa là có ít nhất một công việc thật hoàn thành trong khoảng `[t0 + 21 ngày, t0 + 28 ngày)`:

| Nhóm theo activation 7 ngày | Tổng workspace | Retained tuần thứ tư | Tỷ lệ |
|---|---:|---:|---:|
| Activated | 520 | 312 | 60% |
| Chưa activated trong 7 ngày | 480 | 96 | 20% |
| Toàn bộ cohort | 1.000 | 408 | 40,8% |

Đây là tín hiệu rằng tiêu chí activation phân biệt được những nhóm có kết quả tương lai khác nhau. Tuy nhiên:

- Nhóm có động lực cao có thể vừa dễ activated vừa dễ retained.
- Nhóm có nhiều công việc sẵn có có thể khác nhóm chỉ đang khám phá.
- Hỗ trợ bán hàng hoặc triển khai có thể ảnh hưởng đến cả hai chỉ số.

Không suy ra rằng ép mọi workspace hoàn thành 3 công việc sẽ làm retention tăng từ 20% lên 60%. Trước hết cần kiểm tra liên hệ ở nhiều cohort và phân khúc. Sau đó thử nghiệm một can thiệp tạo giá trị thật, với nhóm đối chứng phù hợp.

### Sản phẩm bàn giao: phiếu đo lường và quy tắc nghiệm thu

Đầu vào của ca là hai cohort A/B nêu trên, sự kiện đã qua kiểm tra chất lượng và định nghĩa `activation_v1` ở mục 2. Đầu ra PM bàn giao cho đội dữ liệu, thiết kế và phát triển gồm phiếu kết quả, bảng nghiệm thu và quyết định tiếp theo dưới đây; đây là ca học tập, không phải kết quả thử nghiệm ngẫu nhiên.

| Hạng mục phiếu kết quả | Nội dung hoàn chỉnh |
|---|---|
| Phạm vi | 500 workspace đủ điều kiện của B; giữ cả workspace không quay lại; đã đủ 28 ngày quan sát và dữ liệu đã đầy đủ |
| Giá trị và activation | Dùng `activation_v1`; bắt đầu tại `workspace_created`; cửa sổ `[t0, t0 + 168 giờ)`; ngày hoàn thành theo múi giờ workspace cố định tại `t0` |
| Kết quả B | Giá trị dưới 24 giờ: `200/500 = 40%`; giá trị 7 ngày: `350/500 = 70%`; activation 7 ngày: `280/500 = 56%` |
| Phân phối thời gian | Trung vị TTFV của 350 workspace đạt giá trị trong 7 ngày là 22 giờ; 150 workspace chưa đạt trong cửa sổ, không có TTFV thực tế được gán thay |
| So sánh A | Giá trị 7 ngày tăng 10 điểm phần trăm; activation tăng 8 điểm phần trăm; trung vị có điều kiện tăng 4 giờ; chưa đủ để khẳng định tác động nhân quả |
| Bằng chứng còn thiếu | Đường tích lũy thời gian, cơ cấu phân khúc và điểm chờ cộng tác; chưa biết nguyên nhân chênh lệch A/B |
| Quyết định hiện tại | Chưa ra mắt rộng một thay đổi dựa riêng vào bảng này; PM cùng nhà phân tích đối chiếu bước nhập dữ liệu, mời và xem kết quả, rồi chọn một giả thuyết để kiểm chứng |
| Điều kiện qua cổng thử nghiệm | Khóa mẫu số, phiên bản, độ trễ dữ liệu; đăng ký trước mức cải thiện cần đạt, cách đánh giá độ bất định và giới hạn chỉ số bảo vệ; chỉ quyết định khi cohort đủ cửa sổ |

Bảng nghiệm thu sau chuyển định nghĩa thành hành vi kiểm tra được; không cần thu thập nội dung công việc để xác nhận các điều kiện này.

| Mã | Given: dữ kiện đã có | When: sự kiện hoặc mốc kiểm tra | Then: kết quả phải nhận |
|---|---|---|---|
| AC1 | Workspace thật; T1 hoàn thành; người hoàn thành là U1 | U2 là thành viên thật khác mở kết quả T1 sau khi hoàn thành | Ghi mốc giá trị đầu tiên tại lần xem hợp lệ sớm nhất; liên kết mã hoàn thành và mã xem |
| AC2 | Đã đạt giá trị; 3 `task_id` thật khác nhau hoàn thành ở 2 ngày; 2 thành viên thật hoạt động | Điều kiện cuối cùng xuất hiện trước `t0 + 168 giờ` | Ghi activation một lần tại thời điểm điều kiện cuối cùng được thỏa |
| AC3 | Chỉ có công việc mẫu, U1 tự xem hoặc tải trước kết quả | Hệ thống tổng hợp sự kiện | Không tạo giá trị đầu tiên từ các bản ghi đó; workspace thật vẫn thuộc mẫu số |
| AC4 | Giá trị đầu tiên đúng tại `t0 + 24 giờ` | Tính chỉ số dưới 24 giờ và 7 ngày | Không tính vào tử số dưới 24 giờ; tính vào tử số 7 ngày nếu dữ liệu hợp lệ |
| AC5 | Giá trị đầu tiên đúng tại `t0 + 168 giờ` | Chốt chỉ số 7 ngày | Không tính vào tử số 7 ngày; vẫn giữ workspace ở mẫu số; lưu mốc để phân tích cửa sổ dài hơn |
| AC6 | Hai bản ghi cùng `event_id`, hoặc cùng công việc bị hoàn thành lại | Tính số công việc hợp lệ | Loại trùng sự kiện và chỉ tính lần hoàn thành hợp lệ đầu của công việc; không làm tăng số công việc riêng biệt |

**Nhánh biên đầu-cuối:** Workspace X bắt đầu lúc 09:00, múi giờ cố định `Asia/Ho_Chi_Minh`. U1 hoàn thành T1 ở `+2 giờ`, T2 ở `+3 giờ`; U2 xem kết quả T1 đúng `+24 giờ`; T3 hoàn thành ở `+26 giờ`. Cả ba là công việc thật, khác nhau; U1/U2 có hoạt động hợp lệ. Kết quả: TTFV của X là 24 giờ, không đạt chỉ số dưới 24 giờ nhưng có giá trị trong 7 ngày; activation tại `+26 giờ` vì khi đó mới đủ ba công việc ở hai ngày lịch. Nếu bản ghi xem được gửi lặp, TTFV và activation không đổi. Nếu bản ghi đến sau thời điểm chốt, báo cáo cũ giữ nguyên ảnh chụp dữ liệu và bản cập nhật phải ghi thời điểm chốt mới; không diễn giải phần dữ liệu bổ sung thành cải tiến sản phẩm.

Ba lựa chọn thiết kế quyết định tính đáng tin của phiếu này:

1. **Workspace thay cho lượt đăng ký:** Giá trị cộng tác phát sinh ở nhóm, nên tử số và mẫu số đều ở cấp workspace; tránh nhân đôi một kết quả khi có nhiều thành viên.
2. **Tách giá trị đầu tiên khỏi activation:** Một lần nhận kết quả có ích chưa chứng minh quy trình đã được thiết lập; nhờ tách mốc, PM biết cần gỡ trở ngại lần đầu hay cải thiện lần dùng tiếp theo.
3. **Giữ người chưa đạt và phiên bản đo:** Mẫu số cố định cùng nhãn trung vị có điều kiện ngăn kết luận “nhanh hơn” do chỉ còn người dễ thành công. Phiên bản và thời điểm chốt giúp phân biệt thay đổi trải nghiệm với thay đổi cách đo.

## 7. Tìm điểm nghẽn bằng funnel và phân tích thời gian

### 7.1. Funnel phải mô tả điều kiện cần, không áp đặt một đường đi tưởng tượng

Một hành trình tham khảo trong ví dụ là:

```text
Tạo workspace
    → Có công việc thật
    → Công việc thật được hoàn thành
    → Thành viên khác xem kết quả
    → Thiết lập hành vi lặp lại để đạt activation
```

Lời mời thành viên có thể diễn ra trước hoặc sau khi tạo công việc. Nếu sản phẩm hỗ trợ nhập dữ liệu hoặc thành viên đã tham gia qua một đường khác, không được loại họ chỉ vì không đi qua một màn hình cụ thể.

Với mỗi bước, đọc cả:

- Tỷ lệ chuyển đổi có điều kiện từ bước trước.
- Tỷ lệ tích lũy trên toàn bộ cohort.
- Thời gian chờ giữa các bước.
- Số đơn vị chưa đến bước sau khi kết thúc cửa sổ.

Ví dụ, 90% người bấm gửi lời mời không có nghĩa 90% workspace có đồng đội tham gia. Cần phân biệt gửi thành công, lời mời đến nơi, người nhận chấp nhận và hành vi cộng tác thực sự xảy ra.

### 7.2. Đọc nơi mất thời gian

Một TTFV dài có thể đến từ các cơ chế khác nhau:

| Quan sát | Giả thuyết cần kiểm tra | Hướng thu thập thêm bằng chứng |
|---|---|---|
| Tạo workspace xong nhưng không có công việc thật | Chưa hiểu nên bắt đầu với tình huống nào | Quan sát phiên dùng có đồng ý, phỏng vấn về công việc ban đầu, xem luồng nhập dữ liệu |
| Có công việc nhưng không có thành viên khác | Lời mời khó hiểu, chưa có lý do mời hoặc người tạo chưa có quyền triển khai | Kiểm tra chuỗi mời và vai trò người tạo |
| Hoàn thành công việc nhưng kết quả không được xem | Chưa tạo được vòng phối hợp | Kiểm tra khả năng tìm kết quả, thông báo phù hợp và thói quen làm việc hiện có |
| Đạt giá trị đầu tiên nhanh nhưng ít activated | Kết quả đầu chưa đủ sức dẫn đến việc dùng tiếp | Kiểm tra giá trị của lần sử dụng thứ hai và chu kỳ công việc tự nhiên |
| TTFV tăng ở một phiên bản ứng dụng | Lỗi hiệu năng, lỗi luồng hoặc thay đổi ghi nhận | Đối chiếu lỗi, tốc độ xử lý và phiên bản sự kiện |

Đừng cộng các trung vị thời gian từng bước để suy ra trung vị TTFV toàn hành trình. Những workspace đi đến từng bước có thể khác nhau; ngay cả trên cùng mẫu, tổng các trung vị cũng không nhất thiết bằng trung vị của tổng.

### 7.3. Phân khúc để hiểu cơ chế, không săn một kết quả đẹp

Các chiều thường có ích:

- Kênh thu hút và lời hứa giá trị người dùng đã thấy trước khi đăng ký.
- Công việc cần giải quyết và mức độ khẩn cấp.
- Quy mô nhóm, vai trò người tạo, nhu cầu tích hợp hoặc nhập dữ liệu.
- Thiết bị, nền tảng, phiên bản, chất lượng mạng.
- Tự phục vụ hay có hỗ trợ triển khai.

Ưu tiên thuộc tính biết tại hoặc trước lúc bắt đầu khi so sánh cohort hay nhóm thử nghiệm. Phân khúc theo một hành vi xảy ra sau can thiệp có thể làm lệch cách diễn giải tác động.

Luôn hiển thị cỡ mẫu. Khi xem nhiều phân khúc nhỏ, một khác biệt lớn có thể chỉ là dao động ngẫu nhiên. Nếu chỉ số gộp thay đổi, kiểm tra cả hiệu quả trong từng phân khúc và tỷ trọng phân khúc. Việc có thêm nhiều nhóm doanh nghiệp triển khai chậm có thể làm TTFV gộp tăng dù từng phân khúc đều cải thiện.

## 8. Chuyển kết quả thành ưu tiên và thử nghiệm

### 8.1. Viết giả thuyết theo cơ chế giá trị

Một giả thuyết đủ cụ thể có dạng:

> Với workspace mới có dữ liệu công việc sẵn ở công cụ khác, việc nhập dữ liệu theo hướng dẫn ngắn sẽ giảm thời gian chuẩn bị công việc thật. Điều này được kỳ vọng làm tăng tỷ lệ đạt giá trị dưới 24 giờ mà không tăng lỗi dữ liệu hoặc yêu cầu hỗ trợ.

Giả thuyết yếu hơn là “rút onboarding từ 6 màn hình còn 3 màn hình sẽ tăng activation”. Số màn hình có thể giảm nhưng phần hướng dẫn cần thiết cũng có thể biến mất. Phải nêu được trở ngại nào được gỡ bỏ và vì sao người dùng sẽ gần giá trị hơn.

Ưu tiên dựa trên số workspace bị ảnh hưởng, mức độ trở ngại, bằng chứng về cơ chế, công sức và rủi ro. Không tự động chọn bước có tỷ lệ rơi lớn nhất: một bước xác nhận cần thiết có thể đang lọc nhu cầu không phù hợp hoặc bảo vệ dữ liệu.

### 8.2. Thiết kế phép kiểm chứng

Một thử nghiệm cho ví dụ nhập dữ liệu cần xác định trước:

- **Đơn vị phân nhóm:** thường là workspace; cân nhắc cấp doanh nghiệp nếu có tương tác làm nhiễu giữa các workspace.
- **Đối tượng đủ điều kiện:** xác định nhất quán trước khi biết kết quả; không chỉ phân tích người đã dùng tính năng nhập.
- **Chỉ số chính:** chẳng hạn tỷ lệ đạt giá trị dưới 24 giờ trên toàn bộ workspace đủ điều kiện được phân nhóm.
- **Chỉ số bổ sung:** tỷ lệ đạt giá trị 7 ngày, activation 7 ngày, đường thời gian đến giá trị.
- **Chỉ số bảo vệ:** lỗi nhập dữ liệu, công việc bị trùng, yêu cầu hỗ trợ, sự cố quyền truy cập và chi phí vận hành.
- **Kết quả muộn:** retention ở cửa sổ đã định nghĩa, khi cohort đủ thời gian.
- **Quy tắc quyết định:** mức cải thiện có ý nghĩa với kinh doanh, độ bất định chấp nhận được, thời gian quan sát và các điều kiện phải dừng.

Phân tích theo nhóm được phân ngẫu nhiên ban đầu, không chỉ theo người đã dùng tính năng mới. Người chủ động dùng tính năng có thể khác người không dùng ngay từ đầu.

Đừng so sánh đơn thuần trung vị TTFV giữa những người đã đạt giá trị ở hai nhánh rồi gọi đó là tác động nhân quả của thử nghiệm. Can thiệp có thể thay đổi chính những ai lọt vào nhóm thành công. Ưu tiên chỉ số tỷ lệ tại cùng mốc thời gian và đường tích lũy trên toàn bộ đơn vị đã phân nhóm.

Trong phân tích sâu hơn, có thể xem thời gian chờ giới hạn trong cửa sổ `W`: mỗi đơn vị đã đạt giá trị đóng góp thời gian thực tế, còn đơn vị chưa đạt trước `W` đóng góp `W` cho **chỉ số giới hạn này**. Đây không phải gán TTFV thực tế của họ bằng `W`. Chỉ số kết hợp cả tốc độ lẫn khả năng đạt giá trị, nên vẫn phải báo cáo tỷ lệ đạt giá trị và giải thích cách tính.

### 8.3. Giữ giá trị thực khi tối ưu

Các cách làm có thể đẩy chỉ số lên nhưng không cải thiện sản phẩm:

- Tự tạo và tự hoàn thành công việc mẫu rồi tính như công việc thật.
- Ép người dùng mời người khác trước khi họ hiểu lợi ích.
- Thay mốc giá trị bằng một sự kiện sớm hơn để báo cáo TTFV giảm.
- Bỏ người không quay lại khỏi mẫu số.
- Gửi thông báo quá mức để tạo một lượt xem được tính là đạt giá trị.

Một quyết định ra mắt tốt cần cân nhắc cả lợi ích và tác hại. Tăng activation đi cùng sự cố quyền truy cập hoặc giảm retention không phải là chiến thắng đủ để mở rộng triển khai.

Nếu thử nghiệm khả quan, có thể ra mắt theo từng nhóm, theo dõi đúng phiên bản định nghĩa và tiếp tục kiểm tra chỉ số bảo vệ. Lộ trình nên ghi rõ giả thuyết đã được ủng hộ ở đâu, giới hạn áp dụng và điều còn chưa biết.

## 9. Minh họa truy vấn cho cohort cố định

Đoạn SQL sau minh họa cách giữ nguyên mẫu số và cửa sổ. Đây là cú pháp gần với PostgreSQL, dùng tham số đặt tên của công cụ truy vấn; cần điều chỉnh theo hệ thống thực tế.

Giả sử có:

- `workspaces(id, created_at, is_eligible_at_creation)`: điều kiện đủ đã được xác định theo quy tắc tại lúc bắt đầu.
- `analytics_events(event_id, workspace_id, event_name, occurred_at, received_at, definition_version, is_qualified)`: có thể có bản ghi gửi lặp.
- Các mốc giá trị và activation đã được tính từ sự kiện nghiệp vụ theo đúng định nghĩa, kể cả điều kiện thành viên thật và công việc thật.

Bốn tham số thời gian:

- `cohort_start`, `cohort_end`: khoảng thời gian tạo workspace, dạng đầu đóng cuối mở.
- `observed_through`: mốc thời gian xảy ra sự kiện mà dữ liệu đã được xác nhận đủ.
- `snapshot_at`: thời điểm chốt các bản ghi đã nhận để tái tạo báo cáo.

```sql
WITH params AS (
    SELECT
        CAST(:cohort_start AS timestamptz) AS cohort_start,
        CAST(:cohort_end AS timestamptz) AS cohort_end,
        CAST(:observed_through AS timestamptz) AS observed_through,
        CAST(:snapshot_at AS timestamptz) AS snapshot_at
),
cohort AS (
    SELECT w.id AS workspace_id, w.created_at
    FROM workspaces w
    CROSS JOIN params p
    WHERE w.is_eligible_at_creation = TRUE
      AND w.created_at >= p.cohort_start
      AND w.created_at < p.cohort_end
      AND w.created_at + INTERVAL '168 hours' <= p.observed_through
),
received_events AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY e.event_id
            ORDER BY e.received_at DESC
        ) AS duplicate_rank
    FROM analytics_events e
    JOIN cohort c ON c.workspace_id = e.workspace_id
    CROSS JOIN params p
    WHERE e.received_at <= p.snapshot_at
),
qualified_events AS (
    SELECT *
    FROM received_events
    WHERE duplicate_rank = 1
      AND definition_version = 'activation_v1'
      AND is_qualified = TRUE
),
per_workspace AS (
    SELECT
        c.workspace_id,
        c.created_at,
        MIN(e.occurred_at) FILTER (
            WHERE e.event_name = 'first_value_qualified'
        ) AS first_value_at,
        MIN(e.occurred_at) FILTER (
            WHERE e.event_name = 'activation_achieved'
        ) AS activation_at
    FROM cohort c
    LEFT JOIN qualified_events e
      ON e.workspace_id = c.workspace_id
     AND e.occurred_at >= c.created_at
     AND e.occurred_at < c.created_at + INTERVAL '168 hours'
    GROUP BY c.workspace_id, c.created_at
)
SELECT
    COUNT(*) AS eligible_workspaces,
    COUNT(first_value_at) AS first_value_7d_workspaces,
    COUNT(activation_at) AS activated_7d_workspaces,
    100.0 * COUNT(*) FILTER (
        WHERE first_value_at < created_at + INTERVAL '24 hours'
    ) / NULLIF(COUNT(*), 0) AS first_value_under_24h_pct,
    100.0 * COUNT(first_value_at)
        / NULLIF(COUNT(*), 0) AS first_value_7d_pct,
    100.0 * COUNT(activation_at)
        / NULLIF(COUNT(*), 0) AS activation_7d_pct,
    PERCENTILE_CONT(0.5) WITHIN GROUP (
        ORDER BY EXTRACT(EPOCH FROM (first_value_at - created_at))
                 / 3600.0
    ) FILTER (
        WHERE first_value_at IS NOT NULL
    ) AS median_hours_among_first_value_7d
FROM per_workspace;
```

Các điểm quan trọng của truy vấn:

1. `LEFT JOIN` giữ cả workspace không có sự kiện. Nếu dùng phép nối chỉ giữ bản ghi khớp, mẫu số có thể bị thu nhỏ thành nhóm đã hoạt động.
2. Điều kiện đủ 7 ngày áp dụng trước khi tổng hợp; kết quả chỉ đại diện phần cohort đã trưởng thành. Nếu muốn báo cáo cả tuần tạo workspace như một cohort trọn vẹn, phải chờ toàn bộ tuần đó đủ thời gian.
3. Sự kiện được loại trùng trước khi chọn phiên bản và tính các mốc.
4. Đơn vị không đạt giá trị vẫn ở mẫu số tỷ lệ, nhưng không bị gán một TTFV giả để tính trung vị.
5. Tên cột trung vị nói rõ đây là trung vị của nhóm đã đạt giá trị trong 7 ngày.
6. Không có workspace đủ điều kiện thì tỷ lệ là `NULL`, không phải 0%.

Truy vấn chỉ minh họa bước tổng hợp. Nó không thay thế việc xác minh sự kiện gốc, quy tắc gộp định danh và độ đầy đủ dữ liệu. Chẳng hạn, cần phát hiện workspace có `activation_at` nhưng thiếu `first_value_at`, hoặc thời điểm activation sớm hơn giá trị đầu tiên. Không sửa lỗi này bằng cách âm thầm loại workspace khỏi mẫu số.

## 10. Cách trình bày kết quả để hỗ trợ quyết định

Một bản tóm tắt hữu ích cho đội sản phẩm nên trả lời lần lượt:

- **Đang đo ai:** đơn vị phân tích, điều kiện đủ và khoảng tạo cohort.
- **Giá trị là gì:** sự kiện giá trị, tiêu chí activation và phiên bản định nghĩa.
- **Quan sát đến đâu:** cửa sổ, mức trưởng thành cohort và thời điểm dữ liệu đầy đủ.
- **Kết quả chính:** tỷ lệ đạt giá trị, activation và phân phối thời gian với mẫu số rõ ràng.
- **Vấn đề tập trung ở đâu:** bước, phân khúc và bằng chứng định tính hỗ trợ.
- **Kết luận chắc đến đâu:** mô tả quan sát hay kết quả thử nghiệm; độ bất định và giới hạn dữ liệu.
- **Quyết định tiếp theo:** ưu tiên nào, giả thuyết nào, thước đo thành công và chỉ số bảo vệ nào.

Ví dụ cách viết từ bảng số liệu trong bài:

> Trong hai cohort đã đủ 28 ngày, tỷ lệ đạt giá trị 7 ngày của B là 70%, cao hơn A 10 điểm phần trăm. Trung vị trong nhóm thành công tăng từ 18 lên 22 giờ, nên chưa thể diễn giải đây là thay đổi tốc độ của toàn bộ cohort. Cần kiểm tra thành phần người dùng và đường tích lũy trước khi quy kết cho thay đổi sản phẩm. Ưu tiên điều tra các workspace bị chậm ở bước cộng tác, thay vì chỉ tối ưu số màn hình đăng ký.

Không biến một quan sát thành cam kết doanh thu hay kết luận nhân quả. Khi chưa đủ bằng chứng, quyết định tốt có thể là đầu tư vào đo lường hoặc thử nghiệm nhỏ, thay vì đưa ngay một tính năng lớn vào lộ trình.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| 1. Gọi “đóng hướng dẫn” là activation dù chưa có công việc thật | Chọn sự kiện sẵn có thay cho kết quả; làm đẹp onboarding mà không chứng minh giá trị | Sai: `tutorial_closed` là đủ. Đúng: xác định kết quả cộng tác, loại dữ liệu mẫu, ghi điều kiện và kiểm tra liên hệ với retention |
| 2. Chỉ dùng workspace có sự kiện làm mẫu số | Phép nối chỉ giữ người hoạt động làm biến mất người bỏ cuộc; tỷ lệ tăng giả | Bắt đầu từ danh sách workspace đủ điều kiện, dùng `LEFT JOIN`; đối chiếu số workspace không có sự kiện vẫn nằm trong `N` |
| 3. Báo trung vị 15 phút là trải nghiệm toàn cohort khi chỉ 20% đạt | Sai lệch chọn người thành công che 80% chưa đạt; tối ưu sai ưu tiên | Ghi “20% đạt trong 7 ngày; trung vị trong nhóm đó 15 phút”; bổ sung đường tích lũy và số chưa đạt |
| 4. Dùng `received_at` để tính TTFV hoặc ép thời gian âm về 0 | Mạng chậm và đồng hồ sai bị nhầm thành tốc độ trải nghiệm; lỗi dữ liệu bị giấu | Dùng `occurred_at` đã xác minh, lưu cả hai mốc; đánh dấu chuỗi bất khả thi, điều tra nguồn và công khai mức độ ảnh hưởng trước khi kết luận |
| 5. So cohort mới có 2 ngày với cohort đủ 7 ngày | Cơ hội quan sát khác nhau làm cohort mới có vẻ yếu; có thể hủy nhầm một cải tiến | Chờ cohort đủ cửa sổ hoặc gắn nhãn tập con đủ thời gian; công bố `observed_through` và kiểm tra độ trễ sự kiện |
| 6. Tính sự kiện đúng `+24 giờ` vào chỉ số dưới 24 giờ, đếm lại cùng công việc | Truy vấn không theo đặc tả biên và khóa chống trùng; đội dữ liệu không tái tạo được dashboard | Áp dụng `< t0 + 24 giờ`, `< t0 + 168 giờ`; loại trùng theo `event_id` và đếm công việc theo `task_id`, kiểm thử AC4–AC6 |
| 7. Kết luận “làm đủ 3 công việc gây retention 60%” | Động lực, nhu cầu và hỗ trợ có thể cùng gây activation lẫn retention; ép hành vi không bảo đảm giá trị | Gọi đây là liên hệ quan sát; kiểm tra nhiều cohort và chạy can thiệp tạo giá trị theo phân nhóm ban đầu, theo dõi cả tác hại |

## Bài thực hành

Các bài là bốn tình huống giả định **độc lập**, không cộng dồn với nhau hoặc với 1.000 workspace ở ví dụ hoàn chỉnh. Làm theo thứ tự: tính toán cơ bản, xử lý biên dữ liệu, phân tích cơ cấu rồi thiết kế phép kiểm chứng.

### Bài 1. Tính toán và diễn đạt chỉ số

Một cohort giả định khác gồm 10 workspace đủ điều kiện. Tất cả đều đã có đúng 7 ngày quan sát đầy đủ, không có lỗi dữ liệu. Giá trị đầu tiên và activation dùng cùng định nghĩa ở ví dụ xuyên suốt. Cột thời gian tính từ lúc tạo workspace.

| Workspace | TTFV quan sát được | Activated trong 7 ngày? |
|---|---:|---|
| W01 | 1 giờ | Có |
| W02 | 2 giờ | Có |
| W03 | 8 giờ | Không |
| W04 | 24 giờ | Có |
| W05 | 72 giờ | Có |
| W06 | 120 giờ | Không |
| W07 | Chưa đạt trong 7 ngày | Không |
| W08 | Chưa đạt trong 7 ngày | Không |
| W09 | Chưa đạt trong 7 ngày | Không |
| W10 | Chưa đạt trong 7 ngày | Không |

Hãy trả lời:

1. Tỷ lệ đạt giá trị dưới 24 giờ, trong 7 ngày và activation 7 ngày là bao nhiêu?
2. Trung vị TTFV trong nhóm đã đạt giá trị trong 7 ngày là bao nhiêu? Phải diễn đạt kết quả thế nào để không gây hiểu lầm?
3. Có thể công bố P90 TTFV của toàn bộ cohort từ dữ liệu này không?
4. Nếu loại W07–W10 trước khi tính tỷ lệ đạt giá trị 7 ngày, điều gì xảy ra?
5. Muốn ưu tiên cải tiến, bạn cần tìm thêm bằng chứng nào trước khi quyết định rút ngắn onboarding?

**Đầu ra:** trả lời đủ năm câu trên, kèm phép tính và một câu diễn giải trung vị không che người chưa đạt.

### Bài 2. Chuẩn hóa biên và sự kiện trùng

Đầu vào gồm 5 workspace thật E01–E05, đều đủ điều kiện và có dữ liệu đầy đủ trong 168 giờ; thời điểm chốt là `t0 + 200 giờ`. Các thời gian dưới đây tính từ `t0` riêng của từng workspace. Đây là các mốc giá trị ứng viên; không có mốc nào khác.

| Workspace | Dữ kiện sự kiện ứng viên |
|---|---|
| E01 | Xem hợp lệ ở giờ 23, nhận ở giờ 30; cùng `event_id` gửi lại ở giờ 31 |
| E02 | Xem hợp lệ đúng giờ 24, nhận ở giờ 25 |
| E03 | Xem công việc mẫu ở giờ 2; không có công việc thật |
| E04 | Không có sự kiện sau khi tạo workspace |
| E05 | Xem hợp lệ đúng giờ 168, nhận ở giờ 169 |

**Đầu ra:** lập bảng TTFV quan sát hợp lệ và cờ dưới 24 giờ / trong 7 ngày cho từng workspace; tính hai tỷ lệ trên mẫu số đúng. Giải thích vì sao không dùng giờ 30 cho E01, không xóa E03/E04, và không tính E05 vào tử số 7 ngày. Không suy ra activation vì đề không cung cấp đủ điều kiện lặp lại.

### Bài 3. Phân biệt cải thiện phân khúc với thay đổi cơ cấu

Hai cohort A/B dưới đây đều trưởng thành, cùng định nghĩa và đo giá trị đầu tiên trong 7 ngày. Phân khúc được xác định tại lúc tạo workspace.

| Cohort | Phân khúc | Workspace đủ điều kiện | Đạt giá trị trong 7 ngày |
|---|---|---:|---:|
| A | Tự phục vụ | 100 | 70 |
| A | Doanh nghiệp có triển khai | 100 | 30 |
| B | Tự phục vụ | 20 | 16 |
| B | Doanh nghiệp có triển khai | 180 | 72 |

**Đầu ra:** tính tỷ lệ của bốn hàng và tỷ lệ gộp cho A/B; viết kết luận tối đa bốn câu giải thích vì sao tỷ lệ gộp có thể giảm dù từng phân khúc tăng. Nêu một cách đối chiếu cơ cấu công bằng hơn và một giới hạn nhân quả còn tồn tại.

### Bài 4. Thiết kế thử nghiệm gỡ điểm chờ cộng tác

Một cohort độc lập có 200 workspace đủ 7 ngày: 120 có công việc thật hoàn thành, 60 đạt giá trị đầu tiên khi thành viên khác xem kết quả, 40 activated. Tám cuộc phỏng vấn có đồng ý trong nhóm đã hoàn thành nhưng chưa có lượt xem cho thấy 5 nhóm nói đồng đội khó tìm kết quả, 3 nhóm chưa cần phối hợp lúc này. Mẫu phỏng vấn nhỏ, không đại diện cho toàn bộ 60 workspace bị kẹt. Đội có thể tạo nguyên mẫu lối vào “Kết quả của nhóm” trong hai tuần; không được ép mời thành viên, gửi thêm thông báo hay nới quyền truy cập.

**Đầu ra:** soạn phiếu thử nghiệm gồm đối tượng, giả thuyết theo cơ chế, đơn vị phân nhóm, chỉ số chính với tử số/mẫu số/cửa sổ, chỉ số bổ sung, ít nhất ba chỉ số bảo vệ và quy tắc quyết định. Nêu điều kiện dữ liệu phải đạt trước khi chạy và vì sao không được chỉ so sánh người đã bấm lối vào mới.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

**Bài 1.**

1. Dưới 24 giờ có W01, W02, W03: `3 / 10 = 30%`. W04 ở đúng giờ thứ 24 không thuộc cửa sổ này. Trong 7 ngày có 6 workspace đạt giá trị: `60%`. Có 4 workspace activated: `40%`.
2. Sáu thời gian thành công là `1, 2, 8, 24, 72, 120` giờ. Trung vị là `(8 + 24) / 2 = 16 giờ`. Cần nói: “60% workspace đạt giá trị trong 7 ngày; trong nhóm đó, trung vị TTFV là 16 giờ”.
3. Chưa thể xác định P90 của toàn cohort trong 7 ngày vì mới 60% đạt giá trị. P90 tính riêng trên 6 workspace thành công là một chỉ số có điều kiện khác, không trả lời câu hỏi về toàn cohort.
4. Tỷ lệ sẽ thành `6 / 6 = 100%`, che khuất 40% workspace chưa đạt giá trị. Đây là sai lệch do chỉ giữ người thành công.
5. Cần biết bốn workspace chưa đạt dừng ở đâu, vì sao họ đăng ký, vai trò người tạo, trở ngại dữ liệu và cộng tác, cũng như liệu luồng hướng dẫn có liên quan đến trở ngại đó hay không. Chỉ giảm số màn hình chưa phải một giải pháp đã có bằng chứng.

**Bài 2.**

| Workspace | TTFV hợp lệ quan sát được | Dưới 24 giờ? | Trong 7 ngày? |
|---|---|---|---|
| E01 | 23 giờ, chỉ tính một lần | Có | Có |
| E02 | 24 giờ | Không | Có |
| E03 | Chưa có mốc hợp lệ trong cửa sổ | Không | Không |
| E04 | Chưa đạt trong cửa sổ | Không | Không |
| E05 | 168 giờ, ngoài cửa sổ 7 ngày | Không | Không |

Tỷ lệ dưới 24 giờ là `1/5 = 20%`; tỷ lệ 7 ngày là `2/5 = 40%`. E01 dùng thời gian xảy ra 23 giờ vì thời gian nhận 30 giờ chỉ phản ánh độ trễ truyền dữ liệu; bản gửi lại không tạo mốc mới. E03/E04 vẫn là workspace thật đủ điều kiện nên không biến mất khỏi mẫu số, dù chưa có giá trị hợp lệ. E05 ở biên phải bị loại khỏi tử số 7 ngày theo khoảng nửa mở, nhưng mốc 168 giờ vẫn hữu ích cho cửa sổ dài hơn.

**Bài 3.** Bốn tỷ lệ lần lượt là `70%`, `30%`, `80%`, `40%`. Tỷ lệ gộp A là `100/200 = 50%`, B là `88/200 = 44%`, giảm 6 điểm phần trăm. Cả hai phân khúc đều tăng 10 điểm phần trăm, nhưng B có tới 90% workspace doanh nghiệp, phân khúc có tỷ lệ thấp hơn, so với 50% ở A. Có thể chuẩn hóa B theo trọng số A: `50% × 80% + 50% × 40% = 60%`, đối chiếu với A 50%; đây là phép mô tả theo cơ cấu cố định, không phải bằng chứng nhân quả. Cần xem cỡ mẫu, độ bất định và khác biệt khác giữa cohort trước khi gán cải thiện cho sản phẩm.

**Bài 4.** Một phiếu hợp lý:

- **Giả thuyết:** Với workspace mới có nhu cầu cộng tác, lối vào rõ ràng giúp đồng đội tìm được kết quả đã có, từ đó tăng tỷ lệ giá trị đầu tiên mà không thay đổi quyền. Không coi 5/8 cuộc phỏng vấn là tỷ lệ phổ biến của toàn cohort.
- **Đối tượng và phân nhóm:** Workspace mới đủ điều kiện, tiêu chí xác định trước kết quả; phân ngẫu nhiên ở cấp workspace trước khi tiếp xúc thay đổi. Nếu cùng doanh nghiệp có khả năng ảnh hưởng lẫn nhau, cân nhắc phân nhóm ở cấp doanh nghiệp và tính cỡ mẫu theo cụm.
- **Chỉ số chính:** Số workspace có giá trị đầu tiên hợp lệ trong `[t0, t0 + 168 giờ)` chia toàn bộ workspace đủ điều kiện được phân vào từng nhánh, không chỉ nhóm đã có công việc hoặc bấm lối vào. Mốc cũ là `60/200 = 30%`, chỉ để mô tả đường cơ sở, không thay nhóm đối chứng.
- **Chỉ số bổ sung:** Giá trị dưới 24 giờ, activation 7 ngày, đường tích lũy TTFV và retention tuần thứ tư khi đủ dữ liệu; trung vị nhóm thành công phải ghi rõ điều kiện.
- **Chỉ số bảo vệ:** Lượt truy cập trái phép, tỷ lệ lỗi mở kết quả, yêu cầu hỗ trợ trên workspace đủ điều kiện; kiểm tra thêm thời gian tải. Mọi sự cố lộ kết quả ngoài quyền là điều kiện tạm dừng và điều tra, không bù trừ bằng activation tăng.
- **Trước chạy:** Kiểm thử quyền và AC1–AC6, chống trùng, gán nhánh ổn định, kiểm tra hai mốc thời gian và độ đầy đủ dữ liệu; xác định trước mức cải thiện tối thiểu, cỡ mẫu, thời gian và ngưỡng bảo vệ. Hai tuần làm nguyên mẫu không đồng nghĩa hai tuần đủ kết luận thử nghiệm.
- **Quyết định:** Chỉ mở rộng khi cohort đủ cửa sổ, hiệu quả đạt ngưỡng kinh doanh đã chốt với độ bất định chấp nhận được và không vi phạm chỉ số bảo vệ; thiếu cỡ mẫu thì kết luận chưa đủ bằng chứng, không tự coi là thắng. Chờ retention trưởng thành trước khi khẳng định lợi ích dài hạn.

Người bấm lối vào mới có thể sẵn động lực hoặc đã có nhu cầu rõ hơn; chỉ so sánh nhóm đó phá vỡ tính tương đồng do phân ngẫu nhiên. Phân tích theo nhánh ban đầu giữ phép kiểm chứng gắn với tác động của việc cung cấp thay đổi cho đối tượng mục tiêu.

</details>

## Câu hỏi tự kiểm tra

1. Khi nào có thể dùng giá trị đầu tiên làm activation, và khi nào cần một tiêu chí mạnh hơn?
2. Vì sao một lời mời đã gửi chưa chứng minh người dùng đã nhận giá trị cộng tác?
3. Với workspace chưa đạt giá trị sau 7 ngày, ta biết gì về TTFV và chưa biết gì?
4. Điều gì xảy ra nếu định nghĩa activation dùng luôn hành vi ở ngày 30 rồi được tuyên bố là dự báo retention ngày 30?
5. Vì sao không cộng các trung vị thời gian từng bước để báo trung vị TTFV toàn hành trình?
6. Nếu không có workspace đủ điều kiện trong kỳ, nên hiển thị tỷ lệ bằng 0% hay không xác định? Vì sao?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. Có thể trùng mốc nếu một lần đạt kết quả đã phản ánh hợp lý việc thiết lập giá trị cốt lõi của sản phẩm và được kiểm chứng. Với công cụ cộng tác hoặc công việc lặp lại, một lần thành công có thể chưa đủ nên cần tiêu chí về sử dụng thật ở các lần tiếp theo; ngưỡng phải phù hợp nhịp công việc.
2. Gửi lời mời là hành động của người tạo, không bảo đảm người nhận tham gia, xem kết quả hay phối hợp. Cần theo dõi kết quả thực sự như lượt xem hợp lệ của thành viên khác, thay vì suy giá trị từ thủ tục gửi.
3. Ta biết chưa quan sát thấy giá trị trong `[t0, t0 + 168 giờ)`; họ có thể đạt ở biên 168 giờ hoặc muộn hơn, hoặc không bao giờ đạt. Không biết TTFV cuối cùng nên không gán bằng 0 hay 7 ngày và không xóa khỏi mẫu số.
4. Định nghĩa đã chứa thông tin tương lai của chính kết quả cần dự báo, tạo rò rỉ thông tin và lập luận vòng tròn. Phải khóa activation ở cửa sổ sớm rồi đánh giá một kết quả ở cửa sổ sau, tách biệt.
5. Trung vị không có tính cộng; các bước còn có thể dựa trên những tập workspace khác nhau. Cần tính tổng thời gian ở từng workspace rồi lấy trung vị trên tập đã đặc tả, kèm tỷ lệ đạt giá trị của toàn cohort.
6. Hiển thị không xác định hoặc `NULL`, kèm `N = 0`. Tỷ lệ 0% hàm ý đã có cơ hội quan sát nhưng không ai đạt; mẫu số rỗng không hỗ trợ kết luận ấy.

</details>

## Checklist nghiệm thu

- [ ] Đơn vị tử số và mẫu số đều là workspace; mỗi workspace xuất hiện đúng một lần trong cohort.
- [ ] Giá trị đầu tiên có điều kiện công việc thật, thành viên thật khác người hoàn thành và thứ tự hoàn thành trước lượt xem.
- [ ] Tiêu chí activation ghi rõ số công việc riêng biệt, hoạt động thành viên, ngày hoàn thành, múi giờ và phiên bản định nghĩa.
- [ ] Mốc `t0` và các biên `<24 giờ`, `<168 giờ` được dùng giống nhau trong đặc tả, truy vấn và dashboard; đã thử sự kiện đúng tại biên.
- [ ] Báo cáo cửa sổ cố định chỉ kết luận trên cohort đủ thời gian; có `observed_through`, thời điểm chốt và ghi chú dữ liệu đến muộn.
- [ ] Workspace không có sự kiện hoặc chưa đạt giá trị vẫn nằm trong mẫu số; không gán TTFV giả để tính phân vị.
- [ ] Tỷ lệ đạt giá trị, activation và trung vị có điều kiện được trình bày cùng mẫu số, số chưa đạt và đơn vị thời gian.
- [ ] Đã kiểm tra sự kiện trùng, công việc mở lại, thời gian âm, thiếu định danh và bất thường activation trước giá trị đầu tiên.
- [ ] So sánh phân khúc hiển thị cỡ mẫu, kiểm tra thay đổi cơ cấu và không diễn giải liên hệ retention thành nhân quả.
- [ ] Phiếu thử nghiệm giữ nhóm phân ngẫu nhiên ban đầu, có ngưỡng quyết định trước chạy, kiểm thử quyền, chỉ số bảo vệ và điều kiện dừng.
- [ ] Thuộc tính theo dõi không chứa nội dung công việc hoặc dữ liệu cá nhân không cần thiết; quyền truy cập và thời hạn lưu được xác nhận.

## Kết luận

Activation giúp xác định một dấu hiệu sớm cho thấy người dùng đang thiết lập giá trị cốt lõi. TTFV giúp hiểu thời gian họ phải chờ trước khi nhận được giá trị đầu tiên. Hai chỉ số hữu ích nhất khi được đọc cùng tỷ lệ đạt giá trị, cửa sổ quan sát, phân khúc và kết quả sử dụng về sau.

Giữ nguyên mẫu số, nói rõ ai chưa đạt giá trị, và kiểm chứng cơ chế trước khi tối ưu. Một cải tiến tốt không chỉ giúp người thành công đi nhanh hơn; nó còn cần giúp đúng người dùng vượt qua trở ngại để nhận được giá trị thực và tiếp tục sử dụng sản phẩm.

## Tài liệu tham khảo

- [Amplitude Docs: No activation event — choose and validate one](https://amplitude.com/docs/data%2Fdata-assistant-user-solutions%2Factivation-event-audit). Tra cách chọn sự kiện phản ánh giá trị và kiểm chứng ứng viên activation; lưu ý tương quan với retention không chứng minh nhân quả.
- [Amplitude Docs: Build a funnel analysis](https://amplitude.com/docs/analytics/charts/funnel-analysis/funnel-analysis-build). Tra cách chọn bước, đối tượng và quan hệ thứ tự sự kiện để tránh ép hành trình thực vào một funnel không phù hợp.
- [Mixpanel Docs: Funnels overview](https://docs.mixpanel.com/docs/reports/funnels/funnels-overview). Tra phân tích chuyển đổi trong cửa sổ thời gian, điểm rơi, phân khúc và câu hỏi về thời gian hoàn thành hành trình.
- [PostgreSQL Documentation: Aggregate Functions](https://www.postgresql.org/docs/current/functions-aggregate.html). Tra khác biệt `COUNT(*)` và `COUNT(cột)`, cách dùng `PERCENTILE_CONT` và xử lý giá trị rỗng khi xây báo cáo activation/TTFV.
