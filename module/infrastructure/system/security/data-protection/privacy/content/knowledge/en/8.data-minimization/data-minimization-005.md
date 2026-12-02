# Giảm tần suất và thời lượng thu thập

## 1. Vì sao thời gian là một chiều quan trọng của tối thiểu hóa dữ liệu?

**Tối thiểu hóa dữ liệu (data minimization)** không chỉ đặt câu hỏi “cần thu những trường nào?”. Nó còn yêu cầu trả lời **cần thu bao nhiêu lần, trong khoảng thời gian nào, vào thời điểm nào và bao giờ phải dừng thu**.

Một ứng dụng học trực tuyến có thể cần biết người học đã hoàn thành bài nào để lưu tiến độ. Tuy nhiên, việc ghi toàn bộ vị trí con trỏ, từng lần chạm, mỗi giây hoạt động và trạng thái màn hình trong suốt phiên học có thể vượt xa mục đích đó. Hai hệ thống cùng thu một loại dữ liệu nhưng khác về **tần suất** và **thời lượng** có thể tạo mức độ theo dõi rất khác nhau.

Trong chương **Tối thiểu hóa dữ liệu** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, bài học này tập trung vào hai quyết định thiết kế:

- **Giảm tần suất thu thập:** chỉ lấy số lần đo, sự kiện hoặc mẫu thực sự cần thiết để đạt mục đích.
- **Giảm thời lượng thu thập:** chỉ bật việc ghi nhận trong khoảng thời gian hoặc tình huống cần thiết, và dừng đúng thời điểm.

Hai quyết định này là một phần của **Privacy by Design** trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, minh bạch, quyền của chủ thể dữ liệu, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.

Sau bài học, người học có thể:

1. Phân biệt tần suất thu thập, thời lượng thu thập, độ phân giải thời gian, tần suất truyền dữ liệu và thời hạn lưu giữ.
2. Chọn cách thu theo sự kiện, theo nhu cầu, định kỳ, thích ứng hoặc theo phiên cho mục đích phù hợp.
3. Thiết kế các điểm **bắt đầu, tạm dừng, kết thúc, hết hạn** có thể kiểm tra được.
4. So sánh lợi ích kỹ thuật và rủi ro của việc giảm tần suất với nguy cơ bỏ sót sự kiện quan trọng.
5. Thiết kế việc giảm thu thập từ ứng dụng, SDK, thiết bị, hàng đợi, collector đến hệ thống phân tích.
6. Chứng minh rằng thay đổi này vẫn đáp ứng mục đích nghiệp vụ, quyền riêng tư và nghĩa vụ áp dụng.

**Câu hỏi trọng tâm:** Nếu một tính năng chỉ cần biết “đã hoàn thành bài học chưa”, tại sao phải ghi lại hành vi của người học mỗi giây trong nhiều giờ?

> **Phạm vi pháp lý:** Nguyên tắc giảm thiểu và giới hạn mục đích có cách diễn đạt, điều kiện và ngoại lệ khác nhau theo pháp luật áp dụng. Một số hoạt động như lưu sự kiện an toàn thông tin, giao dịch bắt buộc hoặc dữ liệu phục vụ yêu cầu pháp lý có thể cần độ bao phủ đặc biệt. Không tự chọn khoảng thu mẫu hay thời hạn cụ thể rồi mặc định đó là mức tuân thủ pháp luật cho mọi hệ thống.

## 2. Năm khái niệm thời gian không nên nhầm lẫn

| Khái niệm | Câu hỏi | Ví dụ trong nền tảng học tập |
| --- | --- | --- |
| **Tần suất thu thập (collection frequency)** | Hệ thống lấy bao nhiêu mẫu/sự kiện trong một đơn vị thời gian? | Ghi vị trí phát video mỗi 60 giây |
| **Thời lượng thu thập (collection duration)** | Hoạt động ghi nhận bắt đầu và kết thúc khi nào? | Chỉ ghi vị trí video khi phiên xem đang hoạt động |
| **Độ phân giải thời gian (temporal granularity)** | Thời điểm được ghi chi tiết đến đâu? | Lưu ngày hoàn thành thay cho từng mili giây nếu đủ |
| **Tần suất truyền (upload/sync frequency)** | Dữ liệu được gửi đi thường xuyên thế nào? | Đồng bộ tiến độ lên máy chủ khi dừng hoặc thoát bài |
| **Thời hạn lưu giữ (retention period)** | Dữ liệu đã thu còn tồn tại bao lâu? | Giữ tiến độ theo chính sách tài khoản; xóa bộ đệm theo vòng đời riêng |

Các khái niệm liên quan nhưng **không thay thế nhau**.

- Giảm số lần **gửi** không có nghĩa giảm số lần **thu** nếu thiết bị vẫn ghi mọi giây và chỉ tải lên theo lô.
- Chỉ giữ dữ liệu trong bảy ngày không làm việc ghi từng giây trở thành tối thiểu nếu mục đích chỉ cần ghi lúc hoàn thành.
- Chỉ thu mỗi 15 phút nhưng duy trì theo dõi liên tục trong nhiều tháng vẫn có thể tạo lịch sử hành vi rất chi tiết.
- Giảm độ chính xác của timestamp không đủ nếu giá trị dữ liệu hoặc các trường khác vẫn làm lộ lịch trình cá nhân.
- Tự động xóa sau một thời hạn là biện pháp vòng đời, không phải căn cứ để thu dữ liệu thừa ngay từ đầu.

### 2.1. Đo số lần thu bằng một mô hình đơn giản

Đối với một nguồn thu định kỳ, số bản ghi ước tính phụ thuộc vào số đối tượng, tần suất, thời lượng hoạt động và số trường được ghi.

~~~text
Số bản ghi ước tính =
    số đối tượng được theo dõi
    × số lần lấy mẫu trên mỗi đối tượng trong một đơn vị thời gian
    × thời lượng theo dõi thực tế
~~~

Ví dụ, một tính năng đang lưu vị trí xem video **mỗi phút** trong một phiên xem dài tám giờ: tối đa khoảng **480 lần ghi cho một phiên** nếu diễn ra liên tục. Nếu chức năng thực sự chỉ cần lưu mỗi 15 phút, cùng phiên đó có khoảng **32 lần ghi theo lịch định kỳ**, tức số lần ghi định kỳ giảm khoảng **15 lần**.

Đây là phép minh họa, chưa tính sự kiện bắt đầu/kết thúc, ghi khi người dùng rời ứng dụng, lỗi mạng hoặc phiên không liên tục. **Không chọn 15 phút chỉ vì số bản ghi giảm:** cần kiểm tra nếu mất 15 phút tiến độ thì trải nghiệm có còn chấp nhận được không. Trong nhiều trường hợp, ghi tại các mốc nội dung hoặc khi có thay đổi trạng thái sẽ đáp ứng mục tiêu tốt hơn.

### 2.2. Ít bản ghi hơn có đồng nghĩa an toàn hơn?

Thông thường, giảm bản ghi không cần thiết giúp giảm dữ liệu tồn tại, chi phí xử lý và một số nguy cơ khi lộ lọt. Tuy nhiên, điều đó **không tự động chứng minh tính hợp pháp hoặc an toàn**. Một bản ghi GPS chính xác tại một địa điểm nhạy cảm vẫn có thể tác động lớn đến cá nhân; một bản ghi chứa token bí mật vẫn không nên thu, dù chỉ một lần.

Cần xét đồng thời **nội dung, độ nhạy, tần suất, thời lượng, người nhận, khả năng liên kết, quyền truy cập và lưu giữ**.

## 3. Bắt đầu từ mục đích, không bắt đầu từ khoảng lấy mẫu

Đội sản phẩm đôi khi đặt câu hỏi “nên tracking mỗi 10 hay 30 giây?”. Câu hỏi trước đó phải là: **chúng ta cần biết điều gì và quyết định nào phụ thuộc vào dữ liệu này?**

| Mục đích | Câu hỏi nghiệp vụ | Dữ liệu có thể đủ | Lưu ý |
| --- | --- | --- | --- |
| Tiếp tục bài đang học | Người học dừng ở vị trí nào? | Mốc nội dung gần nhất hoặc checkpoint theo sự kiện | Cần giới hạn mức mất tiến độ chấp nhận được |
| Ghi nhận hoàn thành bài | Đã hoàn thành chưa? | Sự kiện hoàn thành hợp lệ | Không cần lưu liên tục chuyển động chuột |
| Hiển thị trạng thái đang hoạt động | Phiên có còn hoạt động không? | Tín hiệu tồn tại phiên có giới hạn | Không mặc định xây lịch sử cá nhân lâu dài |
| Phát hiện lỗi ứng dụng | Lỗi nào, khi nào, ở dịch vụ nào? | Mã lỗi, route chuẩn hóa, request ID | Tránh full body, header và định danh không cần |
| Đo hiệu năng | Có bao nhiêu request chậm? | Histogram/tổng hợp độ trễ | Không cần chuỗi metric riêng cho từng người |
| An toàn tài khoản | Có hành vi xác thực bất thường không? | Các sự kiện bảo mật cần thiết theo rủi ro | Tránh bỏ sót sự kiện cần cho phòng chống tấn công |
| Cá nhân hóa gợi ý | Người học quan tâm điều gì theo tính năng? | Chủ đề tự chọn hoặc bài hoàn thành | Xem căn cứ/điều kiện và khả năng từ chối |
| Tính thời gian tính phí theo sử dụng | Mức sử dụng được tính hợp lệ là bao nhiêu? | Bản ghi đo lường theo cơ chế được duyệt | Cần tính chính xác, tranh chấp, yêu cầu lưu giữ |

Một yêu cầu nghiệp vụ tốt nêu rõ **độ chính xác tối thiểu, mức trễ chấp nhận được, tác động khi bỏ sót một mẫu và thời điểm hoạt động phải kết thúc**. Từ đó mới lựa chọn tần suất.

### 3.1. Câu hỏi “tại sao không ít hơn?”

Với từng luồng định kỳ, hãy đặt thử:

1. Nếu bỏ 90% mẫu, chức năng nào mất đi?
2. Có thể chỉ ghi khi một trạng thái **thay đổi**?
3. Có thể tính kết quả trên thiết bị và chỉ gửi **kết quả tổng hợp**?
4. Có thể chỉ thu trong lúc người dùng **chủ động bật tính năng**?
5. Có thể dùng độ chính xác thời gian thấp hơn?
6. Có cần gắn kết quả với danh tính cá nhân không?
7. Sau khi kết thúc phiên, còn lý do nào để tiếp tục thu không?
8. Ai chịu trách nhiệm xác nhận tần suất hiện tại còn cần thiết?

Nếu không nêu được hậu quả cụ thể khi giảm thu thập, đó là tín hiệu cần kiểm tra thiết kế.

## 4. Các chiến lược giảm tần suất thu thập

Không có một cách thu ít dữ liệu hơn phù hợp mọi nhiệm vụ. Các chiến lược dưới đây giải quyết các kiểu nhu cầu khác nhau.

### 4.1. Thu theo sự kiện (event-driven collection)

Chỉ ghi khi có sự kiện có ý nghĩa: bắt đầu bài, chuyển chương, lưu nháp, hoàn thành, phát sinh lỗi. Điều này thường phù hợp hơn việc polling liên tục.

**Ví dụ:** Thay vì gửi “người học vẫn đang xem” mỗi giây, ghi sự kiện mở bài, checkpoint khi chuyển chương và hoàn thành. Nếu mục tiêu là khôi phục vị trí xem, bổ sung một checkpoint hợp lý khi tạm dừng.

Ưu điểm: giảm dữ liệu dư, phản ánh những mốc có ý nghĩa. Giới hạn: cần thiết kế xử lý sự kiện trùng, mất sự kiện, crash và offline; không phù hợp nếu cần tín hiệu liên tục thực sự.

### 4.2. Thu theo yêu cầu (on-demand collection)

Chỉ bật dữ liệu khi người dùng hoặc quy trình hợp lệ kích hoạt một tác vụ cần dữ liệu đó.

Ví dụ: ứng dụng bản đồ chỉ lấy vị trí khi người dùng chọn “Tìm cơ sở đào tạo gần tôi”. Sau khi hiển thị kết quả, dừng truy cập vị trí nếu không còn nhiệm vụ liên quan. Không tự động tiếp tục theo dõi vị trí trong nền.

Ưu điểm: giới hạn thời gian tiếp cận dữ liệu, dễ giải thích theo ngữ cảnh. Giới hạn: cần quản lý rõ vòng đời quyền truy cập và tình huống tác vụ bị hủy, ứng dụng chuyển nền.

### 4.3. Thu định kỳ với khoảng cách dài hơn

Phù hợp khi cần trạng thái cập nhật định kỳ nhưng không cần dữ liệu từng giây, ví dụ sức khỏe dịch vụ ở mức tổng hợp hoặc trạng thái đồng bộ của một quá trình.

Tăng chu kỳ từ 5 giây thành 30 giây có thể giảm số lần ghi định kỳ khoảng sáu lần **nếu các điều kiện khác giữ nguyên**. Trước khi thay đổi, cần đo độ trễ phát hiện lỗi, độ chính xác thống kê và tác động người dùng.

### 4.4. Lấy mẫu (sampling)

Sampling chỉ thu hoặc giữ **một phần mẫu** thay vì toàn bộ, ví dụ một tỷ lệ trace thông thường trong hệ thống quan sát. Nó có thể giảm lượng dữ liệu và chi phí, nhưng cần lưu ý:

- Mẫu giữ lại vẫn có thể chứa dữ liệu cá nhân.
- Lấy mẫu ngẫu nhiên có thể bỏ sót sự kiện hiếm.
- Lấy mẫu thiên lệch theo loại người dùng hoặc thiết bị có thể làm sai lệch phân tích.
- Tail sampling đôi khi yêu cầu giữ dữ liệu tạm trong collector trước khi quyết định.
- Một số sự kiện an toàn hoặc nghĩa vụ ghi nhận không thể tùy tiện lấy mẫu.

Sampling có ích **khi vẫn có mục đích hợp lệ và khả năng đánh giá chất lượng kết quả**; nó không thay thế loại bỏ trường nhạy cảm.

### 4.5. Thu thích ứng (adaptive collection)

Tần suất thay đổi theo trạng thái thực tế. Ví dụ, khi người học đang thao tác trên một trang bài thực sự hoạt động, một số chỉ số kỹ thuật có thể được cập nhật theo chu kỳ; khi tab bị ẩn hoặc ứng dụng tạm dừng, giảm hoặc ngừng ghi.

Một thiết bị đo môi trường có thể ghi dày hơn khi tín hiệu biến động mạnh và thưa hơn khi ổn định, nếu chức năng yêu cầu. Tuy nhiên, **điều kiện tăng tần suất** phải rõ ràng, có giới hạn tối đa và được đánh giá để tránh vô tình tăng thu vào những giai đoạn riêng tư nhất của người dùng.

### 4.6. Tổng hợp tại nguồn (edge/on-device aggregation)

Thiết bị có thể đo nhiều tín hiệu để thực hiện chức năng cục bộ, nhưng chỉ gửi giá trị tổng hợp cần thiết lên máy chủ. Ví dụ, chỉ gửi một thông báo đã hoàn thành bài sau khi ứng dụng cục bộ kiểm tra điều kiện hoàn thành.

Cần phân biệt: **giảm truyền lên máy chủ** chưa chắc là **giảm thu trên thiết bị**. Dữ liệu cục bộ vẫn có thể là dữ liệu cá nhân nếu được lưu, liên kết hoặc dùng cho mục đích khác; cần thiết kế thời hạn sống của bộ đệm và quyền truy cập tương ứng.

## 5. Giảm thời lượng: biết lúc nào bắt đầu và kết thúc

Giảm tần suất mà vẫn theo dõi cả ngày có thể tạo lịch sử hành vi rộng. **Giới hạn cửa sổ thu thập** làm giảm thời gian dữ liệu được hình thành.

Các trạng thái hữu ích:

- **Chưa bắt đầu:** chưa có mục đích hoạt động hoặc chưa đáp ứng điều kiện bắt đầu.
- **Đang thu:** tác vụ có nhu cầu dữ liệu và các điều kiện xử lý phù hợp đã được đáp ứng.
- **Tạm dừng:** ứng dụng vào nền, tác vụ không còn hoạt động hoặc có tín hiệu người dùng muốn dừng.
- **Kết thúc:** mục đích ngắn hạn hoàn thành, người dùng thoát hoặc có sự kiện kết thúc được xác định.
- **Hết hạn:** bộ đệm và dữ liệu tạm được xóa theo vòng đời; quyền truy cập tạm bị thu hồi.

### 5.1. Mô hình vòng đời một phiên thu thập

~~~mermaid
stateDiagram-v2
    [*] --> Inactive
    Inactive --> Collecting: Tác vụ hợp lệ bắt đầu
    Collecting --> Paused: Tạm dừng hoặc chuyển nền
    Paused --> Collecting: Tiếp tục khi còn điều kiện
    Collecting --> Stopped: Hoàn thành/hủy/hết hạn
    Paused --> Stopped: Hết thời gian chờ hoặc hủy
    Stopped --> [*]
~~~

Ở mỗi trạng thái cần quy định **có ghi dữ liệu mới không, dữ liệu tạm nằm ở đâu, có truyền cho bên khác không và có cần xóa dữ liệu chưa đồng bộ không**.

### 5.2. Phải có cơ chế kết thúc khi không nhận được sự kiện cuối

Trên thiết bị thực tế, ứng dụng có thể crash, mất mạng, bị hệ điều hành kết thúc hoặc mất nguồn. Vì vậy, không thể phụ thuộc duy nhất vào sự kiện “người dùng bấm thoát”. Cần một hoặc nhiều biện pháp như:

- Hạn tối đa cho một phiên thu thập.
- Ngừng sau một khoảng không hoạt động đã xác định.
- Thu hồi timer hoặc subscription khi component bị hủy.
- Ngừng dịch vụ nền khi quyền hoặc mục đích không còn.
- Cơ chế dọn bộ đệm hoặc dữ liệu tạm khi khởi động lại.

Mỗi biện pháp cần kiểm thử trên nhiều trạng thái như offline, khôi phục ứng dụng, thay đổi quyền, phiên hết hạn và các thiết bị khác nhau.

## 6. Phân biệt thu thập, truyền, xử lý và lưu giữ theo thời gian

Giảm thu thập liên tục có thể áp dụng ở nhiều tầng, nhưng phải mô tả đúng điều đã giảm.

~~~mermaid
flowchart LR
    A[Cảm biến hoặc tương tác] --> B[Thu trên thiết bị]
    B --> C[Bộ đệm cục bộ]
    C --> D[Đồng bộ hoặc API]
    D --> E[Hàng đợi/collector]
    E --> F[(Kho dữ liệu)]
    F --> G[Phân tích và báo cáo]
    F --> H[Lưu giữ và xóa]
~~~

| Thay đổi | Dữ liệu thực sự giảm ở đâu? | Rủi ro còn lại |
| --- | --- | --- |
| Thu mỗi 60 giây thay vì mỗi giây | Ngay nơi phát sinh | Có thể bỏ lỡ thay đổi giữa các mẫu |
| Chỉ ghi sự kiện hoàn thành | Ở mô hình sự kiện | Cần bảo đảm sự kiện quan trọng không thất lạc |
| Thu mỗi giây nhưng upload mỗi 10 phút | Chỉ giảm số lần truyền | Dữ liệu thô vẫn nằm ở thiết bị/bộ đệm |
| Thu đầy đủ rồi xóa sau một ngày | Giảm thời gian tồn tại | Trong một ngày vẫn có lượng lớn dữ liệu chi tiết |
| Tổng hợp dữ liệu cục bộ rồi chỉ gửi số tổng | Giảm dữ liệu chia sẻ và lưu ở máy chủ | Dữ liệu cục bộ vẫn cần bảo vệ/xóa |
| Lấy mẫu ở collector sau khi SDK đã gửi dữ liệu | Giảm số bản ghi ở kho đích | SDK, mạng, buffer, collector đã tiếp nhận dữ liệu ban đầu |

Tối ưu tốt nhất thường kết hợp **không tạo dữ liệu không cần**, **đặt cửa sổ thu đúng mục đích**, **giới hạn sự kiện hoặc chu kỳ**, **giảm dữ liệu khi truyền** và **quản lý thời hạn ở các kho**.

## 7. Ví dụ 1: lưu tiến độ học thay vì theo dõi từng giây

### 7.1. Thiết kế ban đầu

Ứng dụng gửi một sự kiện mỗi giây gồm ID tài khoản, URL hiện tại, vị trí video, trạng thái con trỏ và thời gian đang xem. Dữ liệu được gửi cả khi tab đang ở nền.

**Vấn đề:** Mục tiêu “cho người học tiếp tục video” không cần toàn bộ thao tác con trỏ hoặc lịch sử từng giây. Ngoài tăng dung lượng, thiết kế có thể tiết lộ thời điểm học và hành vi cá nhân quá chi tiết.

### 7.2. Thiết kế sau khi tối thiểu hóa

Một thiết kế có thể gồm:

1. Lưu **điểm dừng có ý nghĩa** khi người học tạm dừng, đổi bài hoặc rời trang nếu sự kiện kịp gửi.
2. Thêm checkpoint định kỳ thưa hơn trong khi phát, dựa trên mức mất tiến độ tối đa chấp nhận được.
3. Chỉ ghi khi video thực sự phát, không ghi như đang xem nếu video đã tạm dừng hoặc tab nằm ở nền mà tính năng không cần.
4. Chỉ dùng mã bài, vị trí phát và định danh tài khoản cần thiết; bỏ dữ liệu vị trí chuột và các thuộc tính không liên quan.
5. Lưu dữ liệu tạm trên thiết bị khi offline với giới hạn dung lượng/thời gian; xóa bản tạm khi đã đồng bộ an toàn.
6. Tách mục đích “tiếp tục video” khỏi mục đích phân tích hành vi hoặc cá nhân hóa, nếu có.

| Tiêu chí | Trước | Phương án sau |
| --- | --- | --- |
| Tần suất | Ghi mọi giây | Theo checkpoint và sự kiện dừng/chuyển |
| Thời lượng | Cả khi tab không hoạt động | Khi phiên xem thực sự cần theo dõi |
| Trường dữ liệu | URL, con trỏ, thời gian, vị trí video, ID | Mã bài, vị trí video, ID cần thiết |
| Chia sẻ | Tất cả sự kiện qua analytics SDK | Dòng lưu tiến độ riêng, analytics chỉ nhận dữ liệu được duyệt |
| Tiêu chí kiểm tra | Số sự kiện thu được | Tiến độ khôi phục đúng trong giới hạn đã xác định |

### 7.3. Các lỗi nghiệp vụ phải xử lý

- Người học đóng tab đột ngột và không gửi được sự kiện dừng.
- Ứng dụng offline và đồng bộ muộn.
- Hai thiết bị cùng cập nhật tiến độ.
- Event bị gửi lặp.
- Timer tiếp tục chạy khi bài đã dừng.
- Video tua đến cuối nhưng chưa đáp ứng điều kiện hoàn thành bài.

Giải pháp là thiết kế **checkpoint, đồng bộ có kiểm soát, quy tắc giải quyết xung đột và giới hạn tần suất**, không phải lập tức quay về ghi mọi thao tác.

## 8. Ví dụ 2: vị trí địa lý chỉ khi cần tìm cơ sở gần nhất

### 8.1. Mục đích hợp lý nhưng dễ mở rộng

Một ứng dụng cho người học tìm trung tâm đào tạo gần vị trí hiện tại. Để thực hiện một lần tìm kiếm, ứng dụng có thể chỉ cần vị trí tại thời điểm yêu cầu, với độ chính xác đủ để sắp xếp kết quả.

Một thiết kế thu GPS mỗi phút trong suốt ngày, kể cả khi người dùng không tìm trung tâm, có thể tạo hồ sơ di chuyển vượt mục đích. Đây là vấn đề cả về **thời lượng** lẫn **tần suất**.

### 8.2. Thiết kế theo yêu cầu

~~~mermaid
flowchart TD
    A[Người học nhấn tìm gần tôi] --> B[Giải thích nhu cầu dùng vị trí và kiểm tra điều kiện]
    B --> C[Thu vị trí một lần hoặc trong cửa sổ ngắn]
    C --> D[Trả kết quả gần nhất]
    D --> E[Dừng truy cập vị trí]
    E --> F[Xóa dữ liệu tạm theo mục đích]
~~~

Cần xác định:

- Có thể cho người dùng **nhập khu vực thủ công** thay GPS không?
- Cần vị trí chính xác bao nhiêu; có thể dùng quận hoặc thành phố?
- Có thật sự cần gửi tọa độ tới máy chủ hoặc bên thứ ba không?
- Khi người dùng hủy tìm kiếm, việc thu thập có dừng ngay?
- Nếu ứng dụng chuyển nền hoặc mất kết nối, có timeout?
- Có log tọa độ ở SDK, API hoặc analytics không?

Một chức năng dẫn đường liên tục có thể cần cập nhật thường xuyên hơn một chức năng tìm địa điểm một lần. Phải đánh giá **mục đích và đặc điểm kỹ thuật thực sự**, không tự áp chu kỳ của ứng dụng này cho ứng dụng khác.

## 9. Ví dụ 3: giám sát kỹ thuật, audit và dữ liệu an toàn thông tin

Một hệ thống vận hành có thể muốn đo thời gian phản hồi của dịch vụ mỗi giây. Nhưng việc lấy số đo quá thường xuyên hoặc gắn từng phép đo với người dùng có thể không cần.

| Nhu cầu | Phương án giảm thu hợp lý | Điều phải giữ |
| --- | --- | --- |
| Theo dõi tỷ lệ lỗi API | Bộ đếm/tổng hợp theo dịch vụ và route | Khả năng phát hiện lỗi nhanh theo ngưỡng nghiệp vụ |
| Đo độ trễ | Histogram hoặc phân vị ở mức nhóm | Độ chính xác thống kê cần thiết |
| Chẩn đoán request hiếm bị lỗi | Trace lấy mẫu/ghi theo lỗi, ít thuộc tính | Khả năng điều tra một request cụ thể |
| Giám sát đăng nhập bất thường | Các sự kiện xác thực cần thiết theo chính sách | Không bỏ mất sự kiện phục vụ phát hiện tấn công |
| Theo dõi khả năng sử dụng | Sự kiện nghiệp vụ có ý nghĩa | Tránh thu từng thao tác không phục vụ mục đích |
| Lưu chứng cứ sự cố | Thu/phong tỏa dữ liệu trong phạm vi đã được quyết định | Tính toàn vẹn, quyền, hạn lưu và kiểm soát ngoại lệ |

**Quan trọng:** Không tối thiểu hóa bằng cách ngẫu nhiên xóa những sự kiện an toàn bắt buộc. Một hệ thống phát hiện tấn công có thể cần chuỗi sự kiện chi tiết hoặc độ bao phủ nhất định. Cần xác định các loại dữ liệu thiết yếu, giới hạn thuộc tính không cần, phân quyền riêng và lưu giữ theo căn cứ áp dụng.

### 9.1. Sampling và bảo toàn sự kiện quan trọng

Có thể lấy mẫu trace thành công hoặc các event thường xuyên, trong khi giữ đủ sự kiện lỗi nghiêm trọng theo chính sách. Tuy nhiên, sampling theo lỗi có thể tạo **thiên lệch** nếu dùng dữ liệu để suy luận tỷ lệ hành vi người dùng. Phải ghi rõ **dữ liệu được lấy mẫu để phục vụ mục đích nào** và không sử dụng lại ngoài giới hạn thống kê.

### 9.2. Phân biệt debug telemetry với audit log

Debug log giúp sửa phần mềm; audit log có thể cần lưu sự kiện truy cập hoặc thay đổi dữ liệu để bảo vệ an toàn và đáp ứng nghĩa vụ riêng. Tần suất, khả năng xóa, yêu cầu toàn vẹn và thời hạn có thể khác nhau. **Tối thiểu hóa không đồng nghĩa tắt toàn bộ ghi nhận bảo mật**; hãy phân loại và quản trị theo nhiệm vụ.

## 10. Cách thiết kế giới hạn tần suất trong ứng dụng

### 10.1. Chọn kỹ thuật theo nhu cầu

| Kỹ thuật | Phù hợp khi | Rủi ro/cần lưu ý |
| --- | --- | --- |
| **Debounce** | Chỉ cần trạng thái cuối sau khi hành động ngừng, như tìm kiếm | Có thể bỏ thao tác cuối nếu phiên kết thúc mà chưa flush |
| **Throttle** | Giới hạn số lần gửi trong một khoảng, ví dụ cập nhật tiến độ | Có thể bỏ những thay đổi nằm giữa hai lần gửi |
| **Event-driven** | Có mốc nghiệp vụ xác định rõ | Phải xử lý mất sự kiện, lặp và đồng bộ |
| **Periodic checkpoint** | Cần khôi phục trạng thái với giới hạn mất tiến độ | Chu kỳ cần được thử theo trải nghiệm |
| **Sampling** | Có thể chấp nhận mẫu đại diện cho mục đích thống kê | Sai lệch, bỏ sót sự kiện hiếm, dữ liệu giữ lại vẫn có thể là PII |
| **Adaptive interval** | Nhu cầu thay đổi theo trạng thái hệ thống | Phải chứng minh điều kiện tăng tần suất và giới hạn trên |
| **One-shot capture** | Chỉ cần kết quả tại thời điểm yêu cầu | Timeout, quyền trên thiết bị và dọn dữ liệu tạm |

### 10.2. Pseudocode: theo dõi tiến độ theo phiên có giới hạn

~~~text
state = INACTIVE
last_checkpoint = none
max_session_duration = value_approved_for_purpose
checkpoint_interval = value_validated_by_product_tests

on lesson_started:
    if purpose_and_conditions_satisfied:
        state = ACTIVE
        start_session_deadline()
        subscribe_to_relevant_progress_events()

on meaningful_progress_change:
    if state == ACTIVE and checkpoint_is_needed:
        store_minimal_checkpoint()

on lesson_paused_or_tab_inactive:
    if state == ACTIVE:
        store_final_checkpoint_if_necessary()
        state = PAUSED
        stop_periodic_collection()

on lesson_resumed:
    if state == PAUSED and purpose_and_conditions_satisfied:
        state = ACTIVE

on lesson_completed_or_cancelled_or_session_expired:
    store_final_business_event_if_necessary()
    stop_collection()
    dispose_subscriptions_and_timers()
    clear_temporary_buffer_under_policy()
    state = STOPPED
~~~

Đây là **mẫu tư duy**, không phải đoạn code triển khai sẵn. Những giá trị giới hạn phải được quyết định qua yêu cầu nghiệp vụ, rủi ro, quyền và kiểm thử; không tự định nghĩa một chu kỳ phù hợp cho mọi tính năng.

### 10.3. Độ trễ, đồng bộ và tính nhất quán

Giảm tần suất có thể làm dữ liệu không đồng bộ tức thì. Thiết kế cần định nghĩa **mức trễ cho phép**, tính tin cậy và quy tắc khôi phục:

- Thông tin nào chỉ cần **eventually consistent**?
- Thông tin nào cần cập nhật ngay để tránh quyết định sai?
- Nếu người dùng đổi thiết bị, trạng thái nào được chọn?
- Làm sao bảo đảm một sự kiện hoàn thành không bị mất hoặc tính hai lần?
- Khi offline, dữ liệu tạm có giới hạn và tự xóa không?
- Khi rút lựa chọn xử lý, hàng đợi cũ còn được gửi không?

Mục tiêu là **ít dữ liệu hơn nhưng vẫn đúng chức năng**, không phải giảm số bản ghi bất kể hậu quả.

## 11. Giới hạn cửa sổ thu trong SDK, cảm biến và tiến trình nền

Các SDK phân tích và cảm biến có thể bật theo mặc định, ngay cả khi người dùng không dùng tính năng liên quan. Vì vậy cần có **kiểm soát vòng đời** tại nơi khởi tạo và nơi kết thúc.

### 11.1. Các điểm kích hoạt cần thiết kế

- Bắt đầu khi người dùng chủ động dùng tính năng hoặc khi một nhiệm vụ hợp lệ thực sự yêu cầu dữ liệu.
- Tạm dừng khi phiên không hoạt động, tab bị ẩn hoặc trạng thái thiết bị thay đổi.
- Dừng khi người dùng tắt tính năng, rút lựa chọn phù hợp hoặc nhiệm vụ hoàn thành.
- Kết thúc khi timeout, crash, mạng lỗi, người dùng rời phiên hoặc token không còn hợp lệ.
- Không tự động khởi động lại luồng khi ứng dụng mở lại nếu điều kiện xử lý không còn.
- Đóng/tắt subscription, listener, timer và background task, đồng thời kiểm tra bộ đệm còn lại.

### 11.2. Chú ý dữ liệu ghi trong nền

Một ứng dụng không còn hiển thị nhưng vẫn đọc vị trí, microphone hoặc dữ liệu chuyển động có thể kéo dài thời lượng thu ngoài kỳ vọng người dùng. Với các nguồn có rủi ro cao, cần xem xét các biện pháp **thông báo theo ngữ cảnh, phạm vi quyền của hệ điều hành, chỉ báo đang thu thập và khả năng dừng dễ hiểu**, theo luật áp dụng và mục đích thiết kế.

### 11.3. Rủi ro của SDK bên thứ ba

Tắt SDK ở giao diện chưa chắc chấm dứt luồng:

- SDK có thể đã đăng ký auto-tracking.
- Hàng đợi cũ còn được gửi khi kết nối mạng trở lại.
- Bản sao trong collector hoặc nhà cung cấp có vòng đời khác.
- Bản cập nhật SDK có thể bật thêm sự kiện hoặc thay đổi tần suất.

Cần kiểm tra **payload mạng thực tế, cấu hình, phiên bản thư viện, sự kiện thoát, hàng đợi và retention tại nhà cung cấp**, thay vì chỉ dựa trên tên một cờ cấu hình.

## 12. Dữ liệu tạm, hàng đợi và cơ chế gửi theo lô

Một phương án thường được quảng bá là “giảm tracking” bằng cách **gửi dữ liệu một lần mỗi giờ thay vì mỗi phút**. Nhưng nếu ứng dụng vẫn thu từng giây và xếp vào hàng đợi thì **tần suất thu không hề giảm**.

| Thành phần | Điều cần hỏi |
| --- | --- |
| Bộ đệm trên thiết bị | Có lưu từng sự kiện thô không? Bao lâu? |
| Local database | Có tạo lịch sử người dùng có thể truy cập lại không? |
| Queue khi offline | Dữ liệu có tự xóa khi quá hạn hoặc lựa chọn thay đổi không? |
| Batch upload | Có gửi những sự kiện không còn cần thiết? |
| Collector | Có giữ tạm dữ liệu trước khi lấy mẫu/lọc không? |
| Data lake/kho phân tích | Có tạo tập dữ liệu thô ngoài mục đích ban đầu không? |
| Retry/dead-letter queue | Bản ghi thất bại có tồn tại quá hạn hoặc không được kiểm soát? |

**Giảm tần suất truyền** có thể giảm tải mạng nhưng không tự động đáp ứng **giảm tần suất thu thập**. Nếu mục đích chỉ cần số liệu tổng hợp, nên xem có thể **tổng hợp ngay tại nguồn** và xóa sự kiện thô sau khi tạo kết quả.

### 12.1. Khi phiên kết thúc phải dọn trạng thái

Những việc cần kiểm tra gồm hủy listener, dừng timer, xóa hoặc hết hạn buffer, dừng job nền và hạn chế việc gửi lại dữ liệu theo một mục đích đã dừng. Dữ liệu đã gửi cần được quản lý theo chính sách lưu giữ/xóa ở hệ thống tiếp nhận và bên nhận.

## 13. Tác động lên chất lượng dữ liệu, độ chính xác và công bằng

Giảm tần suất chỉ tốt khi vẫn đạt **mức chất lượng dữ liệu cần thiết cho mục đích**. Những rủi ro gồm:

- **Bỏ sót sự kiện hiếm:** lỗi, gian lận hoặc tình huống nguy hiểm có thể không xảy ra đúng thời điểm lấy mẫu.
- **Độ trễ phát hiện:** tăng chu kỳ có thể khiến nhận biết sự cố muộn hơn.
- **Sai lệch mẫu:** nhóm dùng thiết bị cũ hoặc mạng yếu có thể xuất hiện ít hơn.
- **Aliasing:** biến động nhanh bị hiểu sai khi lấy mẫu quá thưa.
- **Mất trạng thái cuối:** debounce có thể chưa flush trước khi ứng dụng bị đóng.
- **Mất khả năng xác định chuỗi sự kiện:** sự kiện đã được tổng hợp không còn đủ chi tiết cho điều tra hợp lệ.

### 13.1. Thiết lập ngưỡng chất lượng có ý nghĩa

Ví dụ với lưu tiến độ học:

| Tiêu chí cần đo | Câu hỏi chấp nhận |
| --- | --- |
| Mức mất tiến độ tối đa | Sau khi crash, người học phải học lại tối đa bao lâu theo mục tiêu sản phẩm? |
| Độ trễ đồng bộ | Khi đổi thiết bị, tiến độ xuất hiện trễ đến mức nào chấp nhận được? |
| Lỗi sự kiện trùng | Có nguy cơ ghi nhận hai lần hoàn thành không? |
| Tỷ lệ phiên lỗi | Tần suất mới có làm tăng trường hợp không lưu tiến độ? |
| Lượng dữ liệu giảm | Số sự kiện và trường dữ liệu cá nhân trên mỗi phiên giảm bao nhiêu? |
| Phạm vi người dùng | Các thiết bị/offline và nhóm người dùng khác nhau có bị ảnh hưởng bất cân xứng? |

Không cần đặt một con số chung trong bài học vì giá trị phù hợp phụ thuộc hệ thống. Điều quan trọng là **định nghĩa tiêu chí trước khi thay đổi và kiểm thử cả chất lượng lẫn mức giảm thu thập**.

### 13.2. Những trường hợp không nên giảm mẫu một cách máy móc

Một số yêu cầu về an toàn, giám sát rủi ro, tính toàn vẹn giao dịch hoặc nghĩa vụ lưu dấu có thể cần đủ dữ liệu. Trong các trường hợp đó, hãy ưu tiên **giảm trường không cần, phân quyền, giới hạn mục đích, lưu giữ và chia sẻ**, thay vì xóa những sự kiện thiết yếu khiến hệ thống không còn an toàn hoặc khó giải trình.

## 14. Đánh giá tính cần thiết và tương xứng

Một thiết kế hợp lý cần ghi **vì sao chọn tần suất, cửa sổ và điều kiện dừng**, không chỉ nêu cấu hình.

Phiếu đánh giá có thể gồm:

| Câu hỏi | Nội dung cần làm rõ |
| --- | --- |
| Mục đích | Quyết định hoặc tính năng nào cần dữ liệu? |
| Đối tượng | Dữ liệu của ai, có trẻ em hoặc người dễ bị tổn thương không? |
| Độ nhạy | Nội dung có dữ liệu sức khỏe, vị trí, sinh trắc, hành vi riêng tư? |
| Chất lượng cần thiết | Độ trễ/độ chính xác/độ bao phủ tối thiểu là bao nhiêu? |
| Phương án ít dữ liệu | Event-driven, on-demand, tổng hợp, đo theo nhóm, sampling? |
| Tần suất | Mức dự kiến và cơ sở chứng minh |
| Thời lượng | Sự kiện bắt đầu/tạm dừng/dừng và timeout |
| Cục bộ và đồng bộ | Dữ liệu được giữ ở thiết bị, queue và backend bao lâu? |
| Bên nhận | Ai xem/nhận dữ liệu, SDK và subprocessor nào liên quan? |
| Minh bạch và quyền | Cá nhân biết, chọn và thực hiện quyền thế nào theo luật? |
| Lưu giữ/xóa | Cơ chế và bằng chứng khi hết mục đích |
| Kiểm thử | Cách chứng minh vẫn đáp ứng chức năng và giảm dữ liệu |
| Người quyết định | Owner, đầu mối privacy/security và sự kiện đánh giá lại |

**Thực hành tốt:** Thử một phương án dữ liệu tối thiểu trước. Nếu không đủ chất lượng, tăng trong phạm vi cần thiết và ghi lại nguyên nhân; tránh bắt đầu bằng tracking tối đa rồi tìm lý do để giữ lại.

## 15. Minh bạch và quyền của chủ thể dữ liệu

Một thiết kế giới hạn thời gian thu giúp người dùng dễ hiểu hơn nhưng vẫn cần đánh giá **cơ sở xử lý, thông báo và các quyền** theo pháp luật áp dụng.

### 15.1. Thông báo đúng ngữ cảnh

Thay vì một câu mơ hồ “ứng dụng theo dõi hoạt động để nâng cao trải nghiệm”, có thể giải thích cụ thể:

> “Khi bạn mở bài học, ứng dụng ghi lại các mốc tiến độ cần thiết để bạn tiếp tục ở lần sau. Việc ghi tiến độ dừng khi phiên học kết thúc. Thông tin được quản lý theo chính sách lưu giữ của tài khoản.”

Câu này chỉ được dùng nếu **hành vi hệ thống và chính sách thực tế** khớp nội dung thông báo. Nếu ứng dụng còn dùng hành vi để cá nhân hóa, phân tích marketing hoặc gửi cho bên thứ ba, cần đánh giá riêng việc thông báo và các điều kiện xử lý đó.

### 15.2. Quyền dừng và thay đổi lựa chọn

Khi một hoạt động phụ thuộc vào lựa chọn hoặc sự đồng ý theo luật áp dụng, người dùng phải có cơ chế thực hiện quyền phù hợp. Hệ thống cần xử lý:

- Dừng tạo sự kiện mới cho mục đích bị dừng.
- Dừng background job, timer, SDK hoặc sensor liên quan.
- Kiểm tra hàng đợi và dữ liệu đã thu chờ gửi.
- Điều phối bên nhận và xử lý dữ liệu đã tạo theo căn cứ hợp lệ.
- Không khởi động lại hoạt động khi app mở lại nếu điều kiện không còn.
- Ghi nhận việc thực thi ở mức cần thiết, tránh tạo lịch sử theo dõi mới.

**Ngừng thu thập, ngừng sử dụng và xóa dữ liệu là ba thao tác khác nhau.** Một yêu cầu rút đồng ý có thể yêu cầu dừng hoạt động dựa vào đồng ý, nhưng phần dữ liệu còn lại và nghĩa vụ lưu giữ phải được xác định theo luật áp dụng, không tự suy ra mọi trường hợp đều cần xóa ngay tất cả bản ghi.

## 16. Quản lý chia sẻ khi giảm tần suất và thời lượng

Dữ liệu có thể được thu ít hơn ở ứng dụng nhưng vẫn bị chia sẻ quá rộng ở nơi tiếp nhận. Một SDK gửi sự kiện tiến độ chỉ khi hoàn thành bài vẫn có thể gửi kèm email, IP, thiết bị và dữ liệu khác tới bên thứ ba.

Trước khi chia sẻ, cần biết:

1. Bên nhận nào được phép tiếp nhận? Họ là processor, controller độc lập hay có vai trò khác theo hoạt động?
2. Trường nào thực sự được gửi; có thể chỉ gửi kết quả tổng hợp hay trạng thái nghiệp vụ?
3. Nhà cung cấp có tự tăng tần suất thu qua SDK, sự kiện nền hoặc chế độ replay không?
4. Khi người dùng dừng tính năng, bên nhận có còn nhận sự kiện hoặc xử lý mục đích đó không?
5. Có luồng truy cập hoặc xử lý xuyên biên giới nào?
6. Có hợp đồng, chỉ dẫn, kiểm soát subprocessor và cơ chế sự cố phù hợp không?
7. Dữ liệu tạm, batch, backup và bản phân tích ở bên nhận giữ bao lâu?

**Không mặc định** giảm tần suất gửi đi đồng nghĩa giảm tần suất nhà cung cấp thu thập ở client. Đối với SDK client, phải kiểm tra cấu hình trên thiết bị và luồng mạng thực tế.

## 17. Giới hạn thời lượng thu không thay thế lịch lưu giữ

Khi camera, GPS hoặc ứng dụng ngừng thu, những bản ghi đã có vẫn tồn tại cho đến khi được xóa hoặc hết thời hạn theo chính sách. Ngược lại, một kho có TTL ngắn vẫn có thể tiếp nhận rất nhiều dữ liệu chi tiết nếu nguồn thu hoạt động liên tục.

~~~mermaid
flowchart LR
    A[Thời điểm bắt đầu thu] --> B[Khoảng đang thu]
    B --> C[Ngừng thu]
    C --> D[Dữ liệu đã lưu vẫn tồn tại theo chính sách]
    D --> E[Hết hạn/xóa hoặc xử lý ngoại lệ hợp lệ]
~~~

Cần thiết kế cả hai câu hỏi:

- **Thu trong bao lâu?** Xem mục đích, điều kiện bắt đầu/dừng, trạng thái nền và timeout.
- **Giữ dữ liệu đã thu bao lâu?** Xem mục đích lưu giữ, nghĩa vụ, giới hạn hệ thống, xóa, backup và bản sao tại bên nhận.

Một bảng kiểm soát vòng đời:

| Vị trí | Trường cần kiểm tra |
| --- | --- |
| Thiết bị | Buffer cục bộ, offline queue, cache, session logs |
| API | Request logs, retry, payload vào backend |
| Message broker | Event tồn đọng, dead-letter queue, TTL |
| Kho nghiệp vụ | Checkpoint, bản ghi sự kiện, thuộc tính người dùng |
| Kho phân tích | Raw events, dữ liệu tổng hợp, nhãn suy luận |
| SDK/nhà cung cấp | Dữ liệu tự thu, thời hạn, sao lưu, subprocessor |
| Dashboard/export | Bản sao báo cáo, quyền truy cập, thời hạn |
| Backup | Vòng đời khôi phục và ngăn dữ liệu hết hạn được tái sử dụng |

Một thiết kế tốt phải nêu **cơ chế thực thi và bằng chứng** chứ không chỉ khẳng định “dữ liệu được giữ trong thời gian cần thiết”.

## 18. Những chỉ số giúp chứng minh đã giảm thu

Chỉ đếm số bản ghi giảm đi có thể chưa đủ. Cần đo mức giảm và chất lượng chức năng song song.

| Chỉ số | Ý nghĩa | Cách diễn giải thận trọng |
| --- | --- | --- |
| Sự kiện trung bình trên mỗi phiên hoạt động | Theo dõi tần suất thực tế | Phải phân nhóm theo tính năng và độ dài phiên |
| Tổng thời gian sensor/SDK hoạt động | Đo thời lượng thu | Cần kiểm tra hoạt động nền |
| Tỷ lệ sự kiện gắn định danh người dùng | Theo dõi phạm vi liên kết cá nhân | Giảm bản ghi nhưng tăng định danh có thể vẫn rủi ro |
| Số trường dữ liệu trên mỗi sự kiện | Đo tối thiểu hóa nội dung | Trường nhạy cảm không thể đánh đồng với trường kỹ thuật |
| Tỷ lệ phiên có sự kiện khi đang pause | Phát hiện thu ngoài mục đích | Cần phân biệt sự kiện cần cho bảo mật |
| Dữ liệu tạm ở thiết bị/queue | Phát hiện thu mà chưa gửi | Đo thời hạn, dung lượng, lỗi xóa |
| Độ trễ khôi phục tiến độ | Bảo đảm tính năng vẫn hoạt động | Cần kiểm thử offline, crash, multi-device |
| Lỗi bỏ sót/ghi trùng sự kiện | Đảm bảo tính đúng của nghiệp vụ | Có thể cần cơ chế đồng bộ thay vì thu dày |
| Số nhà cung cấp nhận sự kiện | Phạm vi chia sẻ | Cần phân tích vai trò và mục đích từng bên |
| Tỷ lệ tác vụ dọn dữ liệu thành công | Hiệu lực vòng đời | Kiểm tra cả bản sao và ngoại lệ |

Giảm sự kiện không luôn giảm tương ứng rủi ro, vì rủi ro phụ thuộc **loại dữ liệu, hậu quả với người dùng, độ liên kết và bên nhận**. Hãy theo dõi cả chỉ số kỹ thuật lẫn phát hiện privacy.

## 19. Kiểm thử vòng đời thu thập và xác minh hiệu quả

### 19.1. Kiểm thử chức năng

- Bắt đầu khi tính năng được kích hoạt hợp lệ.
- Dừng thu khi nhiệm vụ kết thúc.
- Tạm dừng khi app chuyển nền hoặc tab không hoạt động nếu không còn nhu cầu.
- Không tiếp tục thu sau khi quyền/lựa chọn thay đổi theo yêu cầu áp dụng.
- Đóng listener và timer khi chuyển màn hình, hủy tác vụ hoặc khởi động lại.
- Kiểm tra hệ thống offline, mất kết nối, crash và retry.
- Trường hợp hai thiết bị cùng thao tác có lưu chính xác trạng thái không?
- Sự kiện cuối có được đồng bộ mà không kéo dài việc theo dõi sau khi nhiệm vụ kết thúc?

### 19.2. Kiểm thử bảo vệ dữ liệu

- Dùng dữ liệu giả lập chứa email, vị trí và thông tin nhạy cảm để xác minh các trường không cần không đi vào pipeline.
- Đếm sự kiện và khoảng thu theo từng trạng thái ứng dụng, không chỉ xem cấu hình.
- Kiểm tra SDK, API, collector và bên nhận thực tế để phát hiện bản sao.
- Kiểm tra queue khi offline: dữ liệu không được gửi lại sau khi mục đích đã dừng mà nghĩa vụ yêu cầu ngừng.
- Thử yêu cầu truy cập/xóa ở các kho, xét ngoại lệ hợp lệ.
- Kiểm tra log và metric phục vụ **đo mức thu** không tự tạo thêm hồ sơ người dùng chi tiết.

### 19.3. Kiểm thử chất lượng

Các phép đo có thể gồm **mức mất tiến độ sau crash, tỷ lệ khôi phục đúng, độ trễ phát hiện lỗi, tỷ lệ gửi trùng, tỷ lệ bỏ sót sự kiện và tải hệ thống**. Chỉ chấp thuận cấu hình sau khi có bằng chứng vừa đạt mục đích vừa giảm dữ liệu không cần.

## 20. Đánh giá tác động quyền riêng tư cho các luồng thu liên tục

**PIA/DPIA** là công cụ đánh giá tác động đối với cá nhân, không chỉ kiểm tra chi phí lưu trữ hay tải hệ thống. Việc cần thực hiện PIA/DPIA theo quy trình nào phụ thuộc mức rủi ro và pháp luật áp dụng; một số luật có điều kiện bắt buộc riêng.

Các tín hiệu cần xem xét sớm gồm:

- Thu vị trí, âm thanh, hình ảnh hoặc hành vi liên tục.
- Xử lý dữ liệu sức khỏe, sinh trắc hoặc thông tin nhạy cảm.
- Theo dõi nhiều dịch vụ, thiết bị hoặc phiên trong thời gian dài.
- Phân tích hành vi của trẻ em hoặc nhóm dễ bị tổn thương.
- Kết hợp nhiều nguồn để dự đoán đặc điểm cá nhân.
- Quyết định tự động có ảnh hưởng đáng kể đến cơ hội hoặc quyền lợi.
- Dữ liệu được gửi nhiều bên hoặc sang quốc gia khác.
- Tính năng thu trong nền không rõ thời điểm ngừng.

### 20.1. Ví dụ sổ rủi ro

| Hoạt động | Tác động đến cá nhân | Giải pháp giảm thiểu |
| --- | --- | --- |
| Ghi vị trí mỗi phút cả ngày để tìm trung tâm gần nhất | Theo dõi lịch trình, suy ra nơi ở và thói quen | Chỉ lấy vị trí theo yêu cầu, một lần/phiên ngắn, cho chọn khu vực thủ công |
| Theo dõi từng thao tác khi xem bài | Ghi hồ sơ hành vi quá chi tiết | Chỉ ghi checkpoint và sự kiện nghiệp vụ cần thiết |
| Thu âm liên tục trong tính năng phiên âm theo yêu cầu | Có thể ghi cuộc trò chuyện ngoài mục đích | Chỉ bật trong phiên người dùng kích hoạt, hiển thị trạng thái, dừng/hủy đúng lúc |
| SDK tự động ghi hoạt động nền | Theo dõi khi người dùng không dùng tính năng | Điều kiện kích hoạt, dừng subscription, thử lifecycle |
| Sampling bỏ sót sự kiện bảo mật quan trọng | Rủi ro không phát hiện tấn công và gian lận | Phân loại sự kiện thiết yếu; điều chỉnh sampling theo mục đích |
| Buffer giữ dữ liệu sau khi người dùng rút lựa chọn | Tiếp tục xử lý không phù hợp với lựa chọn | Điều phối queue, dừng upload, xóa/hạn chế dữ liệu theo quy định |
| Giữ lịch sử chi tiết nhiều tháng | Tăng hậu quả khi lộ dữ liệu | Giảm nội dung, tần suất, giới hạn thời gian và retention |

PIA/DPIA tốt mô tả **mục đích, phương án ít dữ liệu hơn, phạm vi thu, hậu quả đối với cá nhân, các bên nhận, biện pháp, rủi ro còn lại và người quyết định**. Nếu không thể giảm rủi ro ở mức được phép theo quy trình áp dụng, cần đổi thiết kế hoặc chuyển quyết định lên cấp thẩm quyền trước triển khai.

## 21. Tình huống tổng hợp: ứng dụng học kết hợp tiến độ, analytics và hỗ trợ

### 21.1. Bối cảnh giả định

Ứng dụng **StudyPath** muốn cùng lúc:

1. Cho người học tiếp tục video đang xem.
2. Hiển thị số phút học mỗi ngày.
3. Gợi ý bài kế tiếp.
4. Phát hiện lỗi phát video.
5. Phân tích thao tác chuột/nhấn của người học bằng SDK bên ngoài.

Thiết kế ban đầu ghi từng giây **mã người học, URL chi tiết, vị trí video, timestamp chính xác, thao tác nhấp, trạng thái thiết bị**. SDK tiếp tục ghi một số sự kiện khi người dùng chuyển sang tab khác.

### 21.2. Phân tách mục đích trước khi chọn tần suất

| Mục đích | Dữ liệu tối thiểu gợi ý | Thời điểm/cửa sổ thu | Điểm đánh giá |
| --- | --- | --- | --- |
| Tiếp tục video | Mã bài, checkpoint, ID tài khoản cần thiết | Khi phát và tại các mốc quan trọng | Mức mất tiến độ chấp nhận được |
| Thời lượng học | Khoảng hoạt động hợp lệ được tính/tổng hợp | Trong phiên học thực sự | Định nghĩa phút học, chống đếm thời gian tab ẩn |
| Gợi ý bài | Bài hoàn thành, chủ đề tự chọn nếu đủ | Khi trạng thái/chủ đề thay đổi | Căn cứ cá nhân hóa, quyền và suy luận nhạy cảm |
| Lỗi video | Mã lỗi, trình phát, loại sự cố, request ID | Khi xảy ra lỗi và mẫu kỹ thuật cần thiết | Không ghi token hay thông tin riêng tư |
| Phân tích click | Sự kiện được chọn nếu có mục đích hợp lệ | Chỉ trong phạm vi tính năng đã xét | Có thể thay bằng số liệu tổng hợp hoặc bỏ? |

Không nên sử dụng cùng một dòng telemetry dày đặc cho cả năm mục đích chỉ vì làm vậy thuận tiện.

### 21.3. Phương án kiến trúc sau tối thiểu hóa

~~~mermaid
flowchart TD
    A[Người học mở bài] --> B[Trình phát video]
    B --> C[Checkpoint theo sự kiện và chu kỳ cần thiết]
    C --> D[(Kho tiến độ)]
    B --> E[Tính thời gian học hợp lệ trong phiên]
    E --> F[(Kho tổng hợp)]
    B -->|Khi lỗi| G[Log lỗi đã giới hạn trường]
    G --> H[(Kho quan sát)]
    D --> I[Gợi ý bài theo mục đích được duyệt]
    B -.->|Sự kiện đã được đánh giá| J[SDK phân tích nếu cần]
    B --> K[Đóng/tạm dừng và dọn dữ liệu tạm]
~~~

Một thiết kế này có thể:

- Giảm số lượng sự kiện lưu theo cá nhân.
- Giảm thời gian sensor/SDK hoạt động khi phiên không cần.
- Hạn chế các luồng dữ liệu dùng lại ngoài mục đích.
- Giữ khả năng khôi phục tiến độ và điều tra lỗi bằng dữ liệu đủ dùng.
- Thiết kế điểm ngừng xử lý và lịch lưu cho mỗi kho.

### 21.4. Kế hoạch kiểm chứng

Thử với các trạng thái: **xem liên tục**, **pause 30 phút**, **tab ẩn**, **mất mạng**, **crash**, **đổi thiết bị**, **thoát đột ngột**, **không chọn analytics**, **rút lựa chọn liên quan**. Với mỗi trạng thái, đo:

- Thực tế đã tạo bao nhiêu sự kiện?
- Có trường nào không nằm trong allowlist?
- Khi nào timer và SDK ngừng?
- Buffer giữ gì và gửi khi nào?
- Tiến độ, thời gian học và lỗi có còn chính xác?
- Bên nhận nào có dữ liệu và trong bao lâu?
- Khi người học yêu cầu quyền, có thể xác định các tập liên quan không?

### 21.5. Những thay đổi cần đánh giá lại

Nếu sản phẩm bổ sung nhận diện khuôn mặt, đo cảm xúc qua camera, ghi âm câu trả lời, theo dõi vị trí hoặc chuyển SDK sang nhà cung cấp khác, cần **đánh giá mới** về mục đích, loại dữ liệu, tần suất, thời lượng, căn cứ, rủi ro và điều kiện chia sẻ. Quyết định cũ cho phép lưu tiến độ video không tự động bao phủ dữ liệu mới.

## 22. Mẫu hồ sơ quyết định tần suất và thời lượng

~~~yaml
# Ví dụ học tập; không phải cấu trúc bắt buộc của hệ thống.
activity: save_video_progress
owner: learning_product_team
purpose: allow_resume_from_recent_progress
data_subjects:
  - authenticated_learner
fields:
  - learner_id
  - lesson_id
  - last_playback_checkpoint
collection:
  trigger: active_video_playback
  method: event_and_periodic_checkpoint
  interval: determined_by_product_accuracy_testing
  starts_when: lesson_playback_starts
  pauses_when: playback_paused_or_collection_not_needed
  stops_when: lesson_completed_or_session_expired
  maximum_session: reviewed_against_purpose
local_buffer:
  use_only_when_needed: true
  deletion: after_approved_sync_or_expiry
transmission:
  destinations:
    - approved_progress_service
  no_unapproved_analytics_copy: true
retention:
  policy: separately_approved_schedule
  deletion: documented_including_backups_and_exceptions
legal_and_transparency:
  basis_and_conditions: assessed_under_applicable_law
  notice_and_rights: reviewed_for_actual_processing
validation:
  - crash_resume_accuracy
  - event_volume_per_active_session
  - stop_and_pause_tests
  - offline_queue_expiry
  - payload_and_recipient_inspection
review_triggers:
  - new_field_or_purpose
  - new_sdk_or_recipient
  - new_collection_frequency
  - retention_or_background_behavior_change
~~~

Các giá trị minh họa như **determined_by_product_accuracy_testing** chỉ rõ công việc cần hoàn thành trước phát hành; chúng không được coi là bằng chứng đã phê duyệt.

## 23. Checklist thiết kế và vận hành

### Trước khi triển khai

- [ ] Mục đích và quyết định cần dữ liệu đã được mô tả cụ thể.
- [ ] Đã xem xét phương án **không thu dữ liệu cá nhân**, dữ liệu tổng hợp hoặc xử lý cục bộ.
- [ ] Đã xác định các trường cần thiết và độ chính xác thời gian phù hợp.
- [ ] Đã so sánh event-driven, on-demand, checkpoint, sampling và polling định kỳ.
- [ ] Đã ghi lý do chọn tần suất, giới hạn tối đa và tiêu chí chất lượng.
- [ ] Đã định nghĩa rõ **bắt đầu, tạm dừng, tiếp tục, kết thúc, hết hạn**.
- [ ] Đã thiết kế trường hợp app crash, offline, timeout, tab ẩn và tiến trình nền.
- [ ] Đã kiểm tra SDK/agent có tự thu thêm sự kiện hoặc kéo dài thời gian ghi không.
- [ ] Đã phân biệt giảm **thu thập**, giảm **truyền**, giảm **lưu giữ**.
- [ ] Đã kiểm tra buffer, queue, retry, log, backup và bản sao tại nhà cung cấp.
- [ ] Đã đánh giá căn cứ pháp lý, minh bạch, quyền và xử lý dữ liệu nhạy cảm khi cần.
- [ ] Đã sàng lọc PIA/DPIA và xử lý rủi ro còn lại theo quy trình.
- [ ] Đã ghi owner, bằng chứng kiểm thử, lịch rà soát và điều kiện phát hành.

### Sau khi triển khai

- [ ] Đo số sự kiện và thời gian thu thực tế trên một phiên hoạt động.
- [ ] Kiểm tra không tiếp tục theo dõi khi tính năng dừng hoặc mục đích hết hiệu lực.
- [ ] Kiểm tra định kỳ cấu hình và phiên bản SDK, listener, timer, background job.
- [ ] Giám sát dữ liệu trong hàng đợi, bản tạm, export, log và nhà cung cấp.
- [ ] Đo chất lượng khôi phục tiến độ, độ trễ và tỷ lệ bỏ sót sự kiện cần thiết.
- [ ] Kiểm tra quyền truy cập, retention và tác vụ xóa ở các nơi lưu.
- [ ] Đánh giá lại khi thêm trường, tăng tần suất, kéo dài thời gian, đổi mục đích hoặc bên nhận.

## 24. Các hiểu lầm thường gặp

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “Thu ít trường là đã tối thiểu hóa.” | Còn phải xét số lần thu, thời gian theo dõi, độ chi tiết và thời hạn lưu. |
| “Gửi dữ liệu mỗi giờ là chỉ thu mỗi giờ.” | Thiết bị có thể vẫn thu mỗi giây rồi gửi theo lô. |
| “Xóa sau một ngày nên theo dõi liên tục không có vấn đề.” | Thu liên tục vẫn cần mục đích, tính cần thiết và điều kiện hợp lệ. |
| “Chọn sampling 1% là telemetry đã vô danh.” | Mẫu giữ lại vẫn có thể chứa định danh hoặc dữ liệu nhạy cảm. |
| “Giảm tần suất càng nhiều càng tốt bất kể hậu quả.” | Cần đáp ứng yêu cầu chất lượng, bảo mật và các sự kiện thiết yếu. |
| “Chuyển tab là tracking tự dừng.” | SDK/timer/background task có thể tiếp tục; phải kiểm thử. |
| “Tắt nút trên UI là ngừng mọi xử lý.” | Backend, queue, SDK và bên nhận vẫn có thể tiếp tục xử lý. |
| “Thu một lần không cần cân nhắc privacy.” | Một mẫu có thể chứa dữ liệu rất nhạy cảm hoặc tạo hậu quả đáng kể. |
| “Không lưu trên server là không xử lý dữ liệu cá nhân.” | Dữ liệu thu và lưu cục bộ vẫn cần đánh giá theo bối cảnh. |
| “Một chu kỳ phù hợp cho mọi người và mọi thiết bị.” | Đặc điểm mạng, offline, mục đích và tác động khác nhau. |
| “Mất dữ liệu bảo mật cũng là tối thiểu hóa.” | Có thể làm suy giảm an toàn hoặc không đáp ứng nghĩa vụ ghi nhận. |
| “Thời lượng thu cũng chính là thời gian retention.” | Một cái là giai đoạn tạo bản ghi; cái kia là thời gian dữ liệu đã tạo còn tồn tại. |

## 25. Câu hỏi tự kiểm tra

**Câu 1.** Một ứng dụng thu GPS mỗi giây nhưng chỉ gửi tọa độ lên server một lần mỗi giờ. Ứng dụng đã giảm tần suất **thu** chưa?

**Gợi ý:** Chưa. Nó giảm tần suất truyền, còn thiết bị vẫn tạo dữ liệu mỗi giây. Cần kiểm tra mục đích thu trên thiết bị và vòng đời buffer.

**Câu 2.** Tính năng lưu tiến độ bài học đang ghi 60 sự kiện mỗi phút. Có nên chuyển thẳng sang một sự kiện mỗi giờ không?

**Gợi ý:** Không chọn tần suất chỉ theo mục tiêu giảm sự kiện. Cần biết mức mất tiến độ tối đa chấp nhận được, thử checkpoint theo sự kiện và kiểm tra offline/crash.

**Câu 3.** Một SDK được tắt khi người học rời bài nhưng vẫn có hàng đợi 200 sự kiện chờ mạng. Vấn đề còn lại là gì?

**Gợi ý:** Dữ liệu đã thu có thể tiếp tục được gửi hoặc tồn tại sau khi mục đích/điều kiện xử lý thay đổi. Cần quản lý queue, hạn lưu và việc gửi theo phạm vi nghĩa vụ áp dụng.

**Câu 4.** Vì sao chỉ giảm thời hạn lưu log từ 30 ngày xuống 7 ngày chưa phải là giảm tần suất thu?

**Gợi ý:** Số sự kiện phát sinh mỗi giờ không thay đổi; chỉ thời gian tồn tại sau thu ngắn đi.

**Câu 5.** Lấy mẫu một tỷ lệ nhỏ trace rồi sử dụng để điều tra lỗi hiếm có rủi ro gì?

**Gợi ý:** Có thể bỏ sót sự kiện hiếm, tạo thiên lệch. Cần kiểm tra mục đích phát hiện lỗi và cơ chế giữ đủ sự kiện thiết yếu.

**Câu 6.** Một ứng dụng thu một tọa độ GPS rất chính xác khi người dùng bấm tìm kiếm. Đây đã luôn là dữ liệu không nhạy cảm chưa?

**Gợi ý:** Không. Dù thu ít lần, dữ liệu vị trí chính xác có thể có rủi ro lớn theo ngữ cảnh và pháp luật áp dụng.

**Câu 7.** Trạng thái nào phải kiểm thử khi thiết kế dừng theo dõi trong phiên video?

**Gợi ý:** Pause, tab ẩn, rời trang, hủy, hoàn thành, timeout, crash, offline, app chạy nền và thay đổi quyền/lựa chọn.

**Câu 8.** Nếu một hệ thống cần lưu đầy đủ sự kiện xác thực phục vụ an toàn thông tin, có thể áp dụng tối thiểu hóa ra sao?

**Gợi ý:** Giữ phạm vi sự kiện thiết yếu theo nghĩa vụ, đồng thời giảm trường không cần, giới hạn quyền, mục đích, bên nhận và retention.

## 26. Bài tập tình huống tổng hợp

**Đề bài:** Nền tảng học trực tuyến ghi sự kiện tương tác mỗi giây, thu vị trí chính xác mỗi phút để giới thiệu cơ sở học gần nhất, gửi analytics qua SDK bên ngoài và duy trì một kho tiến độ học. Người học có thể học offline, dùng hai thiết bị và yêu cầu dừng cá nhân hóa. Đội sản phẩm muốn giảm 80% lượng dữ liệu cá nhân được thu mà vẫn giữ trải nghiệm học và khả năng điều tra sự cố.

Hãy chuẩn bị bản thiết kế gồm:

1. **Mục đích riêng:** phân biệt lưu tiến độ, tìm cơ sở gần nhất, phân tích sản phẩm và an toàn thông tin.
2. **Bản đồ dữ liệu:** trường nào được thu, ở thiết bị nào, theo tần suất nào, qua SDK/queue đến những bên nhận nào.
3. **Phân loại rủi ro:** dữ liệu vị trí, hành vi chi tiết, định danh gián tiếp, người học là trẻ em nếu có.
4. **Kỹ thuật giảm thu:** event-driven/checkpoint, one-shot location, sampling hoặc tổng hợp thích hợp, giới hạn thời lượng.
5. **Thời điểm dừng:** trạng thái bắt đầu, tạm dừng, hủy, hoàn thành, timeout và thay đổi lựa chọn.
6. **Chất lượng:** xác định ngưỡng mất tiến độ, mức trễ đồng bộ, độ bao phủ sự kiện an toàn và cách đo sai lệch.
7. **Pipeline:** xử lý dữ liệu ở thiết bị, queue, collector, backend, log, nhà cung cấp, backup.
8. **Quyền riêng tư:** mục đích và cơ sở áp dụng, thông báo, quản lý bên nhận, thực hiện quyền và lịch lưu giữ.
9. **PIA/DPIA:** rủi ro đối với cá nhân, các biện pháp, rủi ro còn lại, người phê duyệt.
10. **Bằng chứng:** kịch bản kiểm thử và số đo trước/sau để chứng minh dữ liệu thực sự giảm, không chỉ giảm số lần tải lên.

**Tiêu chí đạt:** Phương án phải chỉ ra những dữ liệu **không cần tồn tại**, thiết kế được thời gian bắt đầu/kết thúc, có kế hoạch đo chất lượng và phạm vi dữ liệu, đồng thời kiểm soát những bản sao đã hình thành tại SDK, queue, bên nhận và backup. Nếu mục tiêu giảm 80% khiến mất sự kiện thiết yếu, cần điều chỉnh giải pháp dựa trên kiểm thử và rủi ro thay vì giả định tỷ lệ giảm là tiêu chí duy nhất.

## 27. Ghi nhớ

**Giảm tần suất và thời lượng thu thập** là hai cách cụ thể hóa nguyên tắc tối thiểu hóa dữ liệu. Trước mỗi luồng tracking, hãy xác định **mục đích, loại dữ liệu, mức độ chính xác cần thiết, thời điểm bắt đầu, tần suất, điều kiện dừng và vòng đời của dữ liệu đã tạo**.

Ưu tiên thu theo sự kiện hoặc theo nhu cầu khi đáp ứng mục đích, chỉ thu trong khoảng thời gian cần, tránh theo dõi nền và dữ liệu thô không cần thiết, đồng thời kiểm soát SDK, bộ đệm, nhà cung cấp, quyền truy cập, lưu giữ và xóa. **Giảm thu có giá trị khi hệ thống vẫn thực hiện đúng chức năng, tuân thủ điều kiện áp dụng và có bằng chứng rằng dữ liệu cá nhân thực sự được xử lý ở mức cần thiết.**
