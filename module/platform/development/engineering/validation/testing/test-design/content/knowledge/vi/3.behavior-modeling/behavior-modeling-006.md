# Mô hình tương tác giữa người dùng, hệ thống và dependency

## Mục tiêu

Một chức năng thường không hoạt động độc lập. Người dùng gửi yêu cầu qua giao diện; hệ thống kiểm tra dữ liệu và quy tắc nghiệp vụ; sau đó hệ thống có thể gọi dịch vụ bên ngoài, truy vấn kho dữ liệu, gửi thông điệp vào hàng đợi hoặc chờ phản hồi từ một thành phần khác. Kết quả cuối cùng mà người dùng nhìn thấy phụ thuộc vào cả chuỗi tương tác đó.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, mô hình tương tác giúp người thiết kế kiểm thử hiểu ai gửi thông tin cho ai, theo thứ tự nào, với điều kiện gì và hệ thống phản ứng ra sao khi một mắt xích thành công hoặc thất bại. Mô hình này là cơ sở để xây dựng test case có thể truy vết, kiểm tra luồng chính, nhánh thay thế, lỗi dependency và các tác động sau thao tác.

Mục tiêu của dịch vụ là biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, kết quả kỳ vọng và khả năng truy vết rõ ràng. Vì vậy, sơ đồ tương tác cần thể hiện những hành vi có thể kiểm chứng, thay vì chỉ mô tả kiến trúc ở mức khái quát.

## 1. Thành phần của một mô hình tương tác

### 1.1. Người dùng hoặc tác nhân khởi tạo

Người dùng là người trực tiếp thao tác với chức năng, chẳng hạn khách hàng, nhân viên hỗ trợ hoặc quản trị viên. Một tác nhân cũng có thể là hệ thống khác khởi tạo yêu cầu qua API, một lịch chạy tự động hoặc một sự kiện được phát ra từ thành phần khác.

Khi mô hình hóa, hãy xác định:

- Vai trò nào được phép thực hiện hành động?
- Tác nhân bắt đầu tương tác từ màn hình, API hay sự kiện nào?
- Dữ liệu nào được gửi và dữ liệu nào tác nhân có thể quan sát?
- Tác nhân có thể hủy, thử lại hoặc tiếp tục luồng ở bước nào?

Không gộp nhiều vai trò vào một tác nhân chung nếu quyền hoặc hành vi của chúng khác nhau. Ví dụ, khách hàng và nhân viên hỗ trợ có thể cùng xem một đơn hàng nhưng có quyền cập nhật khác nhau.

### 1.2. Hệ thống đang được kiểm thử

Hệ thống đang được kiểm thử (system under test, SUT) là ranh giới mà bài kiểm thử muốn xác minh. Ranh giới này có thể là một màn hình, một ứng dụng, một API hoặc một dịch vụ nghiệp vụ. Cần nêu rõ ranh giới trước khi vẽ sơ đồ, bởi một thành phần được xem là nội bộ trong bài kiểm thử này có thể trở thành dependency trong bài kiểm thử khác.

Ví dụ, khi kiểm thử API đặt lịch, giao diện web là tác nhân bên ngoài và dịch vụ lịch hẹn là SUT. Khi kiểm thử toàn bộ luồng từ giao diện đến dịch vụ lịch hẹn, giao diện, API và các thành phần nội bộ có thể cùng nằm trong phạm vi hệ thống.

### 1.3. Dependency

Dependency là thành phần mà SUT cần tương tác để hoàn thành một hành vi. Tùy sản phẩm, dependency có thể là:

| Loại dependency | Ví dụ | Điều cần xác minh |
|---|---|---|
| Dịch vụ nội bộ | Dịch vụ lịch hẹn, quản lý tồn kho, định giá | Hợp đồng API, dữ liệu gửi và nhận, lỗi nghiệp vụ |
| Nhà cung cấp bên ngoài | Cổng thanh toán, dịch vụ bản đồ, nhà cung cấp email | Phản hồi hợp lệ, lỗi từ nhà cung cấp, timeout và giới hạn sử dụng |
| Kho dữ liệu | Cơ sở dữ liệu, kho tệp | Dữ liệu được đọc hoặc ghi, tính nhất quán và lỗi truy cập |
| Hàng đợi hoặc luồng sự kiện | Message broker, event stream | Thông điệp được tạo, định dạng, khả năng xử lý lặp và trạng thái tiêu thụ |
| Hệ thống định danh | Dịch vụ xác thực hoặc phân quyền | Danh tính, quyền, token hết hạn và kết quả từ chối |
| Thiết bị hoặc môi trường | Máy in, cảm biến, bộ đọc thẻ | Trạng thái sẵn sàng, phản hồi thiết bị và lỗi kết nối |

Với mỗi dependency, ghi rõ mục đích sử dụng, giao thức hoặc kênh tương tác, dữ liệu đầu vào, kết quả có thể trả về và bên chịu trách nhiệm xử lý lỗi. Không cần đưa mọi thư viện hoặc thành phần kỹ thuật vào sơ đồ nếu chúng không ảnh hưởng đến hành vi cần kiểm thử.

### 1.4. Thông điệp và kết quả

Một tương tác thường có thông điệp yêu cầu và thông điệp phản hồi. Thông điệp cần được mô tả đủ để biết dữ liệu nào có ý nghĩa đối với quy tắc nghiệp vụ, chẳng hạn mã người dùng, mã tài nguyên, thời điểm, số lượng, trạng thái hoặc mã lỗi.

Kết quả của tương tác có thể là:

- Phản hồi thành công với dữ liệu hoặc mã định danh.
- Phản hồi nghiệp vụ từ chối yêu cầu, chẳng hạn tài nguyên đã được đặt.
- Lỗi kỹ thuật, chẳng hạn không kết nối được dependency.
- Không có phản hồi trong thời hạn chờ.
- Sự kiện được phát đi và xử lý sau đó, không có phản hồi đồng bộ trực tiếp.

Phân biệt rõ “không tìm thấy dữ liệu”, “không đủ điều kiện”, “dependency gặp lỗi” và “đã gửi yêu cầu nhưng chưa biết kết quả”. Các tình huống này có thể dẫn đến thông báo, trạng thái và cách thử lại khác nhau.

## 2. Xác định ranh giới và trách nhiệm trước khi vẽ

Trước khi mô hình hóa, hãy xác định câu hỏi mà bài kiểm thử cần trả lời. Ví dụ: “Khi người dùng đặt một lịch còn trống, ứng dụng có tạo đặt chỗ đúng một lần và hiển thị mã xác nhận không?” Câu hỏi này giúp giới hạn sơ đồ vào các tương tác ảnh hưởng trực tiếp đến hành vi đó.

Lập danh sách tác nhân và dependency theo bảng:

| Thành phần | Vai trò trong luồng | Dữ liệu gửi hoặc nhận | Nằm trong SUT? |
|---|---|---|---|
| Khách hàng | Chọn ngày và yêu cầu đặt lịch | Ngày, khung giờ, thông tin cần thiết | Không |
| Ứng dụng đặt lịch | Kiểm tra đầu vào, điều phối và hiển thị kết quả | Yêu cầu đặt chỗ, kết quả đặt chỗ | Có |
| Dịch vụ lịch hẹn | Trả khung giờ và xác nhận giữ chỗ | Ngày, mã khung giờ, kết quả đặt | Tùy phạm vi kiểm thử |
| Dịch vụ thông báo | Gửi xác nhận sau khi đặt thành công | Địa chỉ nhận, mã đặt chỗ | Thường là dependency |

Bảng này là ví dụ minh họa. Trong dự án thật, phải xác định ranh giới theo thành phần và trách nhiệm đã được thống nhất trong tài liệu sản phẩm.

Một sơ đồ hữu ích thể hiện được ít nhất:

1. Tác nhân bắt đầu luồng bằng hành động nào.
2. SUT kiểm tra điều kiện nào trước khi gọi dependency.
3. Dependency nào được gọi, với dữ liệu gì và theo thứ tự nào.
4. Các loại phản hồi có thể xảy ra.
5. SUT biến phản hồi thành trạng thái hoặc kết quả nào cho người dùng.
6. Tác động phụ như lưu dữ liệu, phát sự kiện hoặc gửi thông báo.

## 3. Chọn cách biểu diễn tương tác

Không có một loại sơ đồ phù hợp với mọi câu hỏi. Chọn cách biểu diễn giúp người đọc nhìn thấy hành vi cần xác minh.

| Cách biểu diễn | Khi nên dùng | Câu hỏi được trả lời |
|---|---|---|
| Sơ đồ ngữ cảnh | Bắt đầu phân tích một chức năng | Ai hoặc hệ thống nào tương tác với SUT? |
| Sơ đồ ca sử dụng | Xác định mục tiêu và vai trò | Tác nhân muốn đạt mục tiêu gì? |
| Sơ đồ tuần tự (sequence diagram) | Phân tích thứ tự gọi và phản hồi | Thành phần nào gửi thông điệp cho thành phần nào, trước hay sau sự kiện nào? |
| Sơ đồ hoạt động (activity diagram) | Mô tả luồng rẽ nhánh và điều kiện | Hành động tiếp theo phụ thuộc điều kiện nào? |
| Bảng tương tác | Liệt kê hợp đồng, kết quả và nhánh | Với mỗi yêu cầu gọi, dữ liệu và kết quả mong đợi là gì? |
| Mô hình trạng thái | Hành vi phụ thuộc trạng thái hiện tại | Sự kiện nào làm đối tượng chuyển trạng thái? |

Trong thiết kế test case, sơ đồ tuần tự thường hữu ích khi cần kiểm tra tích hợp nhiều dependency. Bảng tương tác bổ sung dữ liệu cụ thể và kết quả kỳ vọng để người kiểm thử có thể thực thi. Nếu luồng có nhiều nhánh, có thể kết hợp sơ đồ tuần tự với bảng điều kiện thay vì làm sơ đồ quá phức tạp.

## 4. Xây dựng sơ đồ tuần tự

Sơ đồ tuần tự mô tả các thông điệp theo thứ tự thời gian từ trên xuống dưới. Mỗi đường dọc đại diện cho một tác nhân hoặc thành phần; mỗi mũi tên thể hiện một thông điệp hoặc lời gọi.

### 4.1. Các ký hiệu thường dùng

| Ký hiệu | Ý nghĩa khi phân tích kiểm thử |
|---|---|
| Lifeline | Thành phần tham gia tương tác |
| Mũi tên gọi | Yêu cầu hoặc lời gọi được gửi đi |
| Mũi tên trả về | Phản hồi hoặc kết quả trả về |
| `alt` | Các nhánh loại trừ nhau theo điều kiện |
| `opt` | Một tương tác chỉ xảy ra khi điều kiện đúng |
| `loop` | Một hoặc nhiều tương tác lặp lại |
| `par` | Các tương tác có thể diễn ra song song |
| Ghi chú | Quy tắc, giả định hoặc giới hạn cần chú ý |

Khi vẽ, đặt tên thông điệp bằng động từ có ý nghĩa nghiệp vụ như `getAvailableSlots`, `reserveSlot` hoặc `sendConfirmation`. Ghi dữ liệu quan trọng ở mức vừa đủ; không đưa bí mật, token hoặc dữ liệu cá nhân không cần thiết vào sơ đồ hay bằng chứng kiểm thử.

### 4.2. Ví dụ: đặt lịch hẹn

Giả sử yêu cầu minh họa đã xác nhận các quy tắc sau:

- Người dùng chọn ngày và yêu cầu xem khung giờ còn trống.
- Ứng dụng kiểm tra ngày hợp lệ trước khi gọi dịch vụ lịch hẹn.
- Khi người dùng chọn một khung giờ, ứng dụng gửi yêu cầu giữ chỗ đến dịch vụ lịch hẹn.
- Nếu khung giờ còn trống, dịch vụ trả về mã đặt chỗ và ứng dụng hiển thị xác nhận.
- Nếu khung giờ đã được người khác đặt, ứng dụng yêu cầu người dùng chọn khung giờ khác.
- Sau khi đặt chỗ thành công, ứng dụng phát yêu cầu gửi thông báo xác nhận qua dependency thông báo.

Sơ đồ sau mô tả luồng chính và các nhánh quan trọng:

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant App as Ứng dụng đặt lịch
    participant Schedule as Dịch vụ lịch hẹn
    participant Notify as Dịch vụ thông báo

    User->>App: Chọn ngày và yêu cầu xem lịch
    App->>App: Kiểm tra ngày và dữ liệu đầu vào
    alt Ngày không hợp lệ
        App-->>User: Hiển thị lỗi đầu vào
    else Ngày hợp lệ
        App->>Schedule: getAvailableSlots(ngày)
        alt Có khung giờ
            Schedule-->>App: Danh sách khung giờ
            App-->>User: Hiển thị khung giờ
            User->>App: Chọn khung giờ
            App->>Schedule: reserveSlot(khung giờ, requestId)
            alt Giữ chỗ thành công
                Schedule-->>App: Mã đặt chỗ
                App-->>User: Hiển thị xác nhận
                App->>Notify: sendConfirmation(mã đặt chỗ)
                Notify-->>App: Đã nhận yêu cầu gửi
            else Khung giờ vừa được đặt
                Schedule-->>App: SLOT_UNAVAILABLE
                App-->>User: Yêu cầu chọn khung giờ khác
            end
        else Không có khung giờ
            Schedule-->>App: Danh sách rỗng
            App-->>User: Thông báo không còn lịch
        end
    end
```

Sơ đồ giúp nhận ra nhiều điểm cần kiểm thử: ngày không hợp lệ phải bị chặn trước lời gọi dependency; danh sách rỗng khác với lỗi dịch vụ; khung giờ có thể hết chỗ sau khi được hiển thị; và thông báo chỉ được yêu cầu sau khi đặt chỗ thành công. Trong ví dụ, phản hồi `Đã nhận yêu cầu gửi` chỉ xác nhận dependency đã tiếp nhận yêu cầu. Nó không chứng minh email hoặc tin nhắn đã đến người nhận.

Nếu yêu cầu thực tế quy định thông báo được gửi đồng bộ, có cơ chế thử lại hoặc đặt chỗ bị hủy khi gửi thông báo thất bại, cần cập nhật sơ đồ theo hợp đồng đó. Không suy ra những hành vi này từ ví dụ.

## 5. Phân tích từng loại tương tác

### 5.1. Kiểm tra đầu vào trước khi gọi dependency

Xác định những điều kiện SUT phải kiểm tra tại chỗ, chẳng hạn định dạng ngày, trường bắt buộc, quyền truy cập hoặc trạng thái hiện tại. Với mỗi điều kiện, ghi rõ:

- Dữ liệu hợp lệ và không hợp lệ.
- Hành vi được phép tiếp tục hoặc phải dừng.
- Dependency có được gọi hay không.
- Thông báo hoặc mã lỗi được trả về.
- Trạng thái dữ liệu có thay đổi hay không.

Một kiểm thử quan trọng là xác minh yêu cầu không hợp lệ bị từ chối trước khi gọi dependency nếu đó là quy tắc đã xác nhận. Có thể dùng mock hoặc bộ đếm lời gọi trong kiểm thử thành phần để xác minh dependency không bị gọi ngoài ý muốn.

### 5.2. Lời gọi đồng bộ và bất đồng bộ

**Đồng bộ** nghĩa là SUT chờ phản hồi trong cùng luồng xử lý trước khi trả kết quả tương ứng. Ví dụ: ứng dụng hỏi dịch vụ lịch hẹn xem khung giờ có còn trống hay không.

**Bất đồng bộ** nghĩa là SUT gửi thông điệp hoặc sự kiện để xử lý sau đó. Bên gửi có thể chỉ nhận xác nhận đã tiếp nhận, còn kết quả cuối cùng xuất hiện sau qua một callback, sự kiện hoặc trạng thái được cập nhật.

| Khía cạnh | Đồng bộ | Bất đồng bộ |
|---|---|---|
| Phản hồi | Thường có trong cùng yêu cầu | Có thể chỉ xác nhận đã nhận thông điệp |
| Thời điểm hoàn tất | Trước khi kết thúc lời gọi | Có thể xảy ra sau đó |
| Lỗi thường gặp | Timeout, lỗi phản hồi, từ chối nghiệp vụ | Không nhận được sự kiện, xử lý trễ, xử lý lặp, thông điệp lỗi |
| Cách xác minh | Kiểm tra phản hồi và kết quả ngay sau thao tác | Kiểm tra thông điệp, trạng thái cuối và điều kiện hội tụ |

Với xử lý bất đồng bộ, không kiểm tra kết quả cuối ngay sau khi gửi thông điệp nếu hợp đồng không bảo đảm điều đó. Hãy xác định điều kiện hoàn tất, khoảng thời gian chờ hợp lý và cách thu thập bằng chứng.

### 5.3. Phản hồi nghiệp vụ và lỗi kỹ thuật

Phản hồi nghiệp vụ là kết quả hợp lệ theo hợp đồng nhưng không đáp ứng yêu cầu của người dùng, ví dụ khung giờ đã được đặt. Lỗi kỹ thuật là tình huống hệ thống không thể hoàn thành lời gọi như dự kiến, ví dụ không kết nối được dịch vụ lịch hẹn.

| Tình huống | Ý nghĩa | Câu hỏi kiểm thử |
|---|---|---|
| Trả dữ liệu thành công | Dependency xử lý yêu cầu và có kết quả | SUT có hiển thị hoặc lưu đúng dữ liệu không? |
| Kết quả rỗng | Lời gọi thành công nhưng không có mục phù hợp | SUT có phân biệt danh sách rỗng với lỗi không? |
| Từ chối nghiệp vụ | Yêu cầu không thể thực hiện theo quy tắc | SUT có giữ trạng thái đúng và hướng dẫn bước tiếp theo không? |
| Lỗi xác thực hoặc phân quyền | Thông tin định danh hoặc quyền không hợp lệ | SUT có xử lý theo hợp đồng và tránh lộ thông tin không? |
| Timeout hoặc mất kết nối | Không nhận được phản hồi trong thời hạn | SUT hiển thị trạng thái phù hợp và xử lý khả năng kết quả chưa xác định ra sao? |
| Phản hồi sai định dạng | Dữ liệu trả về không tuân thủ hợp đồng | SUT có xử lý an toàn và ghi nhận lỗi có thể truy vết không? |

Không gộp mọi lỗi thành một trường hợp “thất bại”. Mỗi loại có thể yêu cầu cách thông báo, phục hồi và trạng thái khác nhau.

### 5.4. Thứ tự, điều kiện và tương tác song song

Thứ tự gọi dependency có thể ảnh hưởng đến kết quả. Ví dụ, hệ thống cần xác minh quyền trước khi truy xuất thông tin riêng tư. Một dependency chỉ được gọi khi điều kiện trước đó đạt. Nếu hai lời gọi có thể chạy song song, cần xác định kết quả nào bắt buộc có trước khi hệ thống trả kết quả.

Đối với từng cặp lời gọi, hãy xác định:

- Lời gọi nào bắt buộc xảy ra trước?
- Lời gọi nào chỉ xảy ra khi một điều kiện đúng?
- Có lời gọi nào được phép chạy song song không?
- Nếu một lời gọi thành công và lời gọi kia thất bại, trạng thái cuối phải như thế nào?
- Có yêu cầu hủy lời gọi còn lại khi luồng đã kết thúc không?

Chỉ ghi nhận quan hệ song song khi yêu cầu hoặc thiết kế xác nhận điều đó. Nếu thứ tự không ảnh hưởng hành vi, không nên áp đặt thứ tự giả tạo trong kỳ vọng kiểm thử.

## 6. Kiểm soát thử lại, timeout và yêu cầu lặp

Dependency có thể chậm, mất kết nối hoặc trả kết quả không xác định. Thử lại là hành vi cần được mô hình hóa vì một lần gửi lặp có thể tạo tác động nghiệp vụ hai lần.

### 6.1. Timeout không đồng nghĩa thao tác chưa xảy ra

Nếu SUT gửi yêu cầu giữ chỗ nhưng không nhận được phản hồi đúng hạn, dịch vụ lịch hẹn có thể đã tạo đặt chỗ thành công trước khi kết nối bị gián đoạn. Vì vậy, trạng thái “timeout” có thể có nghĩa là SUT chưa biết kết quả, không nhất thiết là giao dịch thất bại.

Khi thiết kế kiểm thử, cần xác nhận hợp đồng quy định cách xử lý: truy vấn trạng thái bằng mã yêu cầu, gửi lại với cùng khóa idempotency, chờ sự kiện xác nhận hay yêu cầu người dùng kiểm tra lại. Không tự chọn một cách xử lý nếu tài liệu chưa quy định.

### 6.2. Idempotency và xử lý yêu cầu trùng

Idempotency là tính chất mà việc gửi lặp cùng một yêu cầu được nhận diện theo khóa phù hợp không tạo thêm tác động nghiệp vụ ngoài kết quả đã xác định. Ví dụ, gửi lại yêu cầu đặt cùng khung giờ với cùng `requestId` không nên tạo hai đặt chỗ nếu hợp đồng quy định khóa đó là duy nhất cho thao tác.

Các trường hợp nên xem xét:

- Cùng khóa và cùng nội dung được gửi nhiều lần.
- Cùng khóa nhưng nội dung yêu cầu khác nhau.
- Khác khóa nhưng cùng một người dùng yêu cầu đặt cùng tài nguyên.
- Người dùng bấm nút nhiều lần trong lúc yêu cầu đầu tiên đang xử lý.
- Lần gửi đầu đã thành công nhưng phản hồi bị mất; lần gửi sau được thực hiện.

Kết quả kỳ vọng phải dựa trên phạm vi duy nhất của khóa, thời hạn lưu khóa và quy tắc xử lý trùng đã được xác nhận.

### 6.3. Backoff và giới hạn thử lại

Nếu hệ thống có cơ chế thử lại, ghi rõ điều kiện kích hoạt, số lần tối đa, khoảng chờ và nhóm lỗi được phép thử lại. Không phải lỗi nào cũng nên thử lại: lỗi dữ liệu không hợp lệ thường không thay đổi khi gửi lại, còn lỗi kết nối tạm thời có thể phục hồi.

Kiểm thử nên xác minh số lần gọi, khoảng thời gian hoặc quy tắc backoff theo độ chính xác mà yêu cầu quy định, trạng thái cuối sau khi hết lượt thử và việc không tạo tác động trùng. Nếu kiểm thử thời gian thực khó ổn định, dùng đồng hồ giả hoặc cơ chế điều khiển thời gian trong môi trường kiểm thử khi hệ thống hỗ trợ.

## 7. Chuyển mô hình tương tác thành test case

Sau khi sơ đồ được thống nhất, chuyển từng đường đi hoặc nhánh quan trọng thành test condition. Mỗi test case nên xác định các trường sau:

| Trường | Nội dung |
|---|---|
| Test case ID | Mã duy nhất |
| Liên kết nguồn | Acceptance criteria, quy tắc hoặc sơ đồ/nhánh tương tác liên quan |
| Tác nhân và mục tiêu | Ai khởi tạo và muốn đạt kết quả gì? |
| Tiền điều kiện | Trạng thái SUT và dependency trước khi bắt đầu |
| Dữ liệu yêu cầu | Dữ liệu người dùng gửi và dữ liệu dependency trả về |
| Chuỗi tương tác | Các lời gọi, phản hồi và điều kiện theo thứ tự |
| Kết quả kỳ vọng | Phản hồi người dùng, trạng thái dữ liệu và tác động phụ |
| Bằng chứng | Mã tương quan, log, sự kiện, ảnh giao diện hoặc dữ liệu xác minh được phép |

Ví dụ bộ test case cho chức năng đặt lịch:

| Test case | Điều kiện và dữ liệu | Kết quả kỳ vọng |
|---|---|---|
| TC-BOOK-01: Ngày hợp lệ | Người dùng chọn ngày hợp lệ; dịch vụ trả về hai khung giờ | Ứng dụng gọi dịch vụ lịch hẹn đúng dữ liệu và hiển thị hai khung giờ |
| TC-BOOK-02: Ngày không hợp lệ | Người dùng chọn ngày nằm ngoài quy tắc được phép | Ứng dụng hiển thị lỗi đầu vào và không gọi dịch vụ lịch hẹn |
| TC-BOOK-03: Không có lịch | Dịch vụ trả về danh sách rỗng | Ứng dụng hiển thị trạng thái không có khung giờ; không diễn giải thành lỗi hệ thống |
| TC-BOOK-04: Giữ chỗ thành công | Khung giờ còn trống; dịch vụ trả mã đặt chỗ | Ứng dụng hiển thị xác nhận và phát yêu cầu thông báo theo hợp đồng |
| TC-BOOK-05: Khung giờ vừa được đặt | Dịch vụ trả `SLOT_UNAVAILABLE` | Ứng dụng không hiển thị xác nhận thành công và hướng dẫn chọn khung giờ khác |
| TC-BOOK-06: Dependency timeout | Dịch vụ không phản hồi trong thời hạn quy định | Ứng dụng xử lý theo quy tắc timeout; không tự thông báo đặt chỗ thất bại nếu kết quả vẫn chưa xác định |
| TC-BOOK-07: Gửi thông báo thất bại | Đặt chỗ đã thành công; dịch vụ thông báo trả lỗi | Trạng thái đặt chỗ và cách xử lý thông báo tuân theo quy tắc nghiệp vụ đã xác nhận |
| TC-BOOK-08: Gửi lặp yêu cầu | Cùng `requestId` được gửi lại sau khi phản hồi đầu bị mất | Không tạo đặt chỗ trùng nếu hợp đồng idempotency quy định như vậy |

Các test case TC-BOOK-06 đến TC-BOOK-08 cần được cụ thể hóa theo chính sách timeout, thông báo và idempotency của sản phẩm. Bảng trên nêu mục tiêu kiểm thử, không tự đặt ra chính sách thay cho yêu cầu.

### 7.1. Xác minh cả kết quả trực tiếp và tác động phụ

Một thao tác có thể tạo ra nhiều kết quả. Với đặt lịch, cần kiểm tra phản hồi trên giao diện, trạng thái đặt chỗ trong hệ thống và yêu cầu thông báo được phát ra. Chỉ kiểm tra màn hình xác nhận có thể bỏ sót lỗi lưu dữ liệu hoặc gửi sự kiện.

Ngược lại, không xác minh một tác động phụ nếu acceptance criteria không yêu cầu hoặc nó nằm ngoài phạm vi bài kiểm thử. Hãy chỉ rõ nguồn bằng chứng và quyền truy cập cần thiết để tránh dựa vào dữ liệu không đáng tin cậy.

### 7.2. Dùng test double đúng mục đích

Test double là thành phần thay thế dependency thật trong một số loại kiểm thử. Chọn loại thay thế dựa trên câu hỏi cần xác minh:

| Loại | Công dụng | Ví dụ |
|---|---|---|
| Stub | Trả phản hồi đã định trước | Dịch vụ lịch hẹn luôn trả về danh sách hai khung giờ |
| Mock | Ghi nhận và xác minh lời gọi | Kiểm tra ứng dụng không gọi dịch vụ khi ngày đầu vào sai |
| Fake | Cung cấp triển khai đơn giản có hành vi thực dụng | Kho lịch trong bộ nhớ hỗ trợ giữ và giải phóng khung giờ |
| Simulator | Mô phỏng hành vi của hệ thống hoặc thiết bị | Mô phỏng cổng thông báo có độ trễ hoặc lỗi kết nối |

Test double giúp kiểm tra nhánh lỗi và điều kiện hiếm gặp có thể khó tái tạo với dependency thật. Tuy nhiên, nếu chỉ kiểm thử với mock, nhóm có thể không phát hiện sự không tương thích giữa hợp đồng thực tế và cách tích hợp. Vì vậy, cần có kiểm thử tích hợp hoặc contract test phù hợp để xác minh định dạng, giao thức và cách diễn giải phản hồi.

## 8. Kiểm thử hợp đồng giữa SUT và dependency

Hợp đồng tương tác xác định cách hai thành phần trao đổi thông tin. Một hợp đồng thường bao gồm:

- Địa chỉ hoặc kênh gọi và phương thức tương tác.
- Trường bắt buộc, kiểu dữ liệu, định dạng và giới hạn.
- Cấu trúc phản hồi thành công và các mã lỗi.
- Quy tắc xác thực, phân quyền và thời hạn hiệu lực.
- Timeout, giới hạn tần suất, thử lại và idempotency nếu có.
- Quy tắc tương thích phiên bản và xử lý trường dữ liệu mở rộng.

Contract test xác minh SUT và dependency thống nhất về hợp đồng. Ví dụ, nếu SUT gửi `slotId` nhưng dịch vụ lịch hẹn yêu cầu `appointmentSlotId`, tích hợp có thể thất bại dù từng thành phần hoạt động riêng. Kiểm thử hợp đồng nên bao phủ cả phản hồi thành công và những phản hồi lỗi có ý nghĩa.

Khi dependency do bên thứ ba cung cấp, không nên giả định môi trường thử nghiệm luôn có cùng dữ liệu, độ trễ hoặc giới hạn như môi trường thật. Ghi nhận môi trường, phiên bản hợp đồng và dữ liệu mô phỏng được sử dụng để kết quả có thể tái lập.

## 9. Khả năng quan sát và truy vết một tương tác

Một luồng nhiều thành phần có thể khó điều tra nếu không biết các lời gọi thuộc cùng một thao tác người dùng. Khi hệ thống hỗ trợ, dùng mã tương quan (correlation ID) hoặc mã yêu cầu xuyên suốt để liên kết log, lời gọi dependency và sự kiện.

Bằng chứng hữu ích có thể gồm:

- Mã yêu cầu hoặc mã tương quan của thao tác.
- Thời điểm gửi và nhận lời gọi, thời lượng xử lý.
- Dependency được gọi và kết quả ở mức mã trạng thái.
- Trạng thái trước và sau của đối tượng nghiệp vụ.
- Sự kiện được phát ra hoặc được tiêu thụ.
- Kết quả người dùng nhìn thấy.

Chỉ thu thập dữ liệu cần thiết cho việc xác minh. Không đưa mật khẩu, token truy cập, thông tin thanh toán nhạy cảm hoặc dữ liệu cá nhân không cần thiết vào log, ảnh chụp hay báo cáo kiểm thử.

Một ma trận truy vết có thể liên kết tiêu chí, nhánh tương tác và test case:

| Acceptance criteria | Nhánh hoặc tương tác | Test case |
|---|---|---|
| AC-BOOK-01: Xem lịch còn trống | Ngày hợp lệ → gọi `getAvailableSlots` → nhận danh sách | TC-BOOK-01 |
| AC-BOOK-02: Chặn dữ liệu ngày sai | Ngày không hợp lệ → dừng trước dependency | TC-BOOK-02 |
| AC-BOOK-03: Hiển thị khi không có lịch | Dependency trả danh sách rỗng | TC-BOOK-03 |
| AC-BOOK-04: Xác nhận đặt chỗ | `reserveSlot` thành công → hiển thị mã đặt chỗ | TC-BOOK-04 |
| AC-BOOK-05: Xử lý xung đột | Dependency trả `SLOT_UNAVAILABLE` | TC-BOOK-05 |
| AC-BOOK-06: Xử lý lỗi tích hợp | Timeout hoặc lỗi thông báo theo hợp đồng | TC-BOOK-06, TC-BOOK-07 |

Các mã AC trong bảng là mã ví dụ. Trong dự án thật, thay bằng mã tiêu chí nguồn đã được phê duyệt. Một tiêu chí có thể liên kết với nhiều nhánh và một test case có thể xác minh nhiều điểm tương tác nếu mục tiêu và kết quả vẫn rõ ràng.

## 10. Lỗi thường gặp khi mô hình hóa

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Không xác định ranh giới SUT | Không rõ thành phần nào cần kiểm thử và thành phần nào là dependency | Ghi rõ phạm vi cho từng bài kiểm thử |
| Bỏ sót tác nhân hoặc dependency | Luồng thực tế thiếu một mắt xích quan trọng | Đối chiếu mục tiêu người dùng với các lời gọi và tác động phụ |
| Chỉ vẽ luồng thành công | Không có cơ sở kiểm thử lỗi nghiệp vụ và lỗi kỹ thuật | Thêm nhánh rỗng, từ chối, timeout và phản hồi sai hợp đồng |
| Nhầm xác nhận tiếp nhận với hoàn tất | Kiểm tra sai thời điểm hoặc kết luận sai trạng thái | Phân biệt phản hồi đồng bộ, xác nhận nhận thông điệp và kết quả cuối |
| Không mô hình hóa yêu cầu lặp | Có thể tạo dữ liệu hoặc tác động nghiệp vụ trùng | Xác nhận khóa idempotency, phạm vi và chính sách thử lại |
| Đặt thứ tự gọi không có căn cứ | Test case áp đặt hành vi không nằm trong yêu cầu | Chỉ quy định thứ tự khi có ràng buộc nghiệp vụ hoặc kỹ thuật đã xác nhận |
| Mock mọi dependency trong mọi kiểm thử | Không phát hiện sai lệch hợp đồng tích hợp | Kết hợp kiểm thử thành phần, contract test và tích hợp |
| Sơ đồ quá chi tiết | Khó nhận ra nhánh quan trọng và nhanh lỗi thời | Chỉ thể hiện thông điệp ảnh hưởng đến hành vi đang kiểm thử; tách sơ đồ khi cần |
| Không gắn mã nguồn | Khó biết test case cần cập nhật khi yêu cầu đổi | Liên kết tiêu chí, nhánh tương tác và test case hai chiều |

## 11. Checklist trước khi chốt mô hình

- [ ] Mục tiêu kiểm thử và ranh giới SUT đã được xác định.
- [ ] Tác nhân và dependency liên quan đã được liệt kê đúng vai trò.
- [ ] Mỗi thông điệp có bên gửi, bên nhận và dữ liệu có ý nghĩa.
- [ ] Thứ tự gọi, điều kiện rẽ nhánh và tương tác song song được mô tả đúng căn cứ.
- [ ] Luồng thành công, kết quả rỗng, từ chối nghiệp vụ và lỗi kỹ thuật quan trọng đã được xem xét.
- [ ] Lời gọi đồng bộ được phân biệt với xử lý bất đồng bộ.
- [ ] Timeout, thử lại, yêu cầu lặp và trạng thái chưa xác định được xem xét khi có liên quan.
- [ ] Kết quả trực tiếp và tác động phụ được xác định theo yêu cầu.
- [ ] Test double và kiểm thử hợp đồng phù hợp với mục tiêu xác minh.
- [ ] Test case có liên kết đến acceptance criteria hoặc quy tắc nguồn.
- [ ] Bằng chứng kiểm thử có thể truy vết và không chứa dữ liệu nhạy cảm không cần thiết.

Khi mô hình đã rõ, nhóm có thể dùng từng nhánh và lời gọi để xây dựng dữ liệu, test case và cách quan sát kết quả. Nếu hợp đồng dependency hoặc hành vi khi lỗi chưa được xác nhận, hãy ghi nhận điểm cần làm rõ trước khi chốt kỳ vọng kiểm thử.
