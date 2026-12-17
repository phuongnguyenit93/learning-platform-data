# Liên kết quyết định trải nghiệm với tiêu chí kiểm thử

Một thiết kế giao diện có thể trông hợp lý trong bản mẫu nhưng vẫn thất bại khi người dùng thao tác trên điện thoại thật: nút bị bàn phím che, yêu cầu quyền truy cập đến quá sớm, thông báo “Đã lưu” gây hiểu nhầm, hoặc màn hình tải không kết thúc khi mất mạng. Để bảo đảm chất lượng trải nghiệm, nhóm phát triển phải trả lời được hai câu hỏi cho từng lựa chọn thiết kế: **quyết định này giải quyết nhu cầu nào của người dùng** và **cần bằng chứng gì để biết quyết định hoạt động đúng**?

Bài học thuộc chương **Thiết kế trải nghiệm** của module **MOBILE_APPLICATION_DEVELOPMENT**, tập trung vào phát triển, kiểm thử và phát hành ứng dụng Android/iOS. Trọng tâm là chuyển quyết định trải nghiệm (UX) thành tiêu chí chấp nhận kiểm chứng được, rồi nối các tiêu chí đó với ca kiểm thử, thước đo và bằng chứng thực tế. Phương pháp áp dụng cho ứng dụng viết bằng SDK gốc lẫn giải pháp đa nền tảng như Flutter hoặc React Native; những khác biệt của hệ điều hành vẫn phải được thử nghiệm riêng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **nhu cầu người dùng**, **quyết định UX**, **giả thuyết UX**, **tiêu chí chấp nhận**, **ca kiểm thử** và **bằng chứng**.
2. Chuyển các câu mơ hồ như “dễ dùng”, “nhanh”, “không gây khó chịu” thành hành vi có điều kiện, kết quả quan sát được và cách đo cụ thể.
3. Tạo bảng truy vết từ quyết định UX tới một hoặc nhiều tiêu chí kiểm thử trên Android/iOS.
4. Viết kịch bản Given–When–Then cho luồng di động có mạng yếu, bị gián đoạn, cần quyền truy cập và thay đổi kích thước màn hình.
5. Chọn phương pháp xác minh phù hợp: kiểm thử tự động, thử nghiệm khả dụng, kiểm thử trợ năng, đo hiệu năng và dữ liệu sau phát hành.
6. Đọc bằng chứng để quyết định giữ, sửa hoặc loại bỏ một lựa chọn trải nghiệm.

## 2. Vì sao quyết định UX phải gắn với kiểm thử?

Xét một nhóm phát triển ứng dụng kiểm kê hàng hóa. Nhóm thiết kế ghi: “Người dùng luôn yên tâm khi lưu phiếu”. Nhóm kỹ thuật hiểu là “API trả HTTP 200 thì hiện thông báo thành công”. Hai phát biểu này không tương đương. Nếu nhân viên làm việc trong kho mất sóng, dữ liệu có thể chưa được gửi lên máy chủ; nếu kết nối bị ngắt sau khi server xử lý, yêu cầu gửi lại có nguy cơ tạo bản ghi trùng.

Nếu không có tiêu chí chung, một tính năng có thể được tuyên bố “hoàn thành” dù:

- Bản thiết kế chỉ mô tả trạng thái mạng ổn định và dữ liệu hợp lệ.
- Lập trình viên chỉ xác nhận nút hoạt động trong đường đi thành công.
- QA chỉ thử trên một điện thoại với kích thước chữ mặc định.
- Người dùng thực tế không biết phiếu đã được lưu trên máy hay đã được máy chủ xác nhận.
- Ứng dụng mất dữ liệu khi hệ điều hành kết thúc tiến trình.

**Liên kết quyết định UX với kiểm thử** nghĩa là mỗi lựa chọn quan trọng có lý do, phạm vi, hành vi kỳ vọng, phương pháp kiểm chứng và bằng chứng thực hiện. Một lựa chọn có thể phải được kiểm tra ở nhiều tầng; một UI test chạy xanh không tự chứng minh mọi khía cạnh của trải nghiệm.

Ví dụ hoàn chỉnh:

> **Nhu cầu:** kỹ thuật viên phải lưu phiếu tại nơi mạng chập chờn.  
> **Quyết định UX:** cho phép lưu bền vững trên máy và hiện “Đã lưu trên thiết bị · Chờ đồng bộ”.  
> **Tiêu chí chấp nhận:** mất mạng, nhấn Lưu, tắt rồi mở lại ứng dụng vẫn còn phiếu; không hiển thị “Đã gửi” trước xác nhận từ máy chủ.  
> **Ca kiểm thử:** ngắt mạng → lưu → kết thúc tiến trình → mở lại → kiểm tra giao diện và dữ liệu đã ghi.  
> **Bằng chứng:** ảnh trạng thái, kết quả kiểm tra dữ liệu, thiết bị và phiên bản ứng dụng được ghi trong báo cáo.

Ở đây, yêu cầu “đã lưu” có ý nghĩa **nghiệp vụ**. Chỉ xuất hiện toast hoặc spinner chưa chứng minh dữ liệu bền vững. Để xác nhận hành vi thực tế cần kiểm tra cả giao diện và nơi lưu dữ liệu.

## 3. Chuỗi truy vết: từ nhu cầu đến bằng chứng

~~~mermaid
flowchart TD
    A["Nhu cầu, bối cảnh sử dụng"] --> B["Quyết định UX và lý do"]
    B --> C["Giả thuyết cần khảo sát"]
    B --> D["Tiêu chí chấp nhận"]
    C --> E["Thử nghiệm với người dùng"]
    D --> F["Ca kiểm thử kỹ thuật"]
    E --> G["Bằng chứng"]
    F --> G
    G --> H{"Đủ cơ sở chấp nhận?"}
    H -- "Đạt" --> I["Phát hành và theo dõi"]
    H -- "Chưa đạt" --> B
    I --> J["Phản hồi và dữ liệu thực tế"]
    J --> B
~~~

### 3.1. Định nghĩa từng thành phần

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Nhu cầu và bối cảnh** | Ai cần làm gì, trong hoàn cảnh nào? | Nhân viên hiện trường cần ghi phiếu khi không có Internet. |
| **Quyết định UX** | Chọn cách tương tác hoặc phản hồi nào? | Ghi dữ liệu cục bộ trước, báo trạng thái chờ gửi. |
| **Lý do** | Vì sao lựa chọn này có thể giúp người dùng? | Tránh mất công nhập lại và giảm sự không chắc chắn. |
| **Giả thuyết UX** | Người dùng có hiểu và thao tác tốt hơn không? | Nhãn “Chờ đồng bộ” giúp phân biệt lưu trên máy và gửi server. |
| **Tiêu chí chấp nhận** | Hệ thống phải thể hiện hành vi nào? | Sau khi báo lưu, mở lại app vẫn còn phiếu. |
| **Ca kiểm thử** | Thử bằng thao tác và điều kiện nào? | Mất mạng, lưu, kết thúc tiến trình, mở lại. |
| **Bằng chứng** | Kết quả nào cho thấy đạt hoặc không đạt? | Trạng thái UI, bản ghi cục bộ, nhật ký chạy test. |

Hai loại bằng chứng thường bị nhầm:

- **Bằng chứng về tính đúng đắn:** một tiêu chí có thể được xác nhận đúng/sai trong bối cảnh xác định, chẳng hạn phiếu đã lưu vẫn tồn tại sau khi mở lại.
- **Bằng chứng về khả năng sử dụng:** cần quan sát người thật, chẳng hạn họ có hiểu nhãn “Chờ đồng bộ” và biết phải làm gì tiếp theo hay không.

Một bài UI test có thể xác nhận nhãn được hiển thị đúng, nhưng không thể kết luận mọi người dùng hiểu thuật ngữ đó.

### 3.2. Gắn mã để giữ liên kết

Một hệ mã đơn giản:

- **UX-01:** quyết định UX số 01.
- **AC-01.1:** tiêu chí chấp nhận thứ nhất của quyết định UX-01.
- **TC-01.1-A:** ca kiểm thử thứ nhất cho AC-01.1.
- **EV-01.1-A:** bằng chứng của một lượt kiểm thử.

Mã có thể được quản lý trong issue tracker, tài liệu kỹ thuật hoặc hệ thống quản trị test. Mục đích là khi một ca thất bại, nhóm truy ngược được về tiêu chí, quyết định và nhu cầu; khi sửa quyết định, nhóm biết những ca nào cần chạy lại.

## 4. Viết tiêu chí chấp nhận rõ ràng

Một tiêu chí đủ tốt thường xác định:

1. **Điều kiện ban đầu:** người dùng, dữ liệu, trạng thái mạng, quyền truy cập, thiết bị và trạng thái ứng dụng.
2. **Sự kiện kích hoạt:** chạm nút, nhận phản hồi server, từ chối quyền, đổi hướng màn hình hay khởi động lại.
3. **Kết quả quan sát được:** nội dung hiển thị, điều hướng, dữ liệu được giữ, thông báo hoặc khả năng hoàn thành.
4. **Trường hợp thất bại và hồi phục:** nếu mạng yếu, bộ nhớ đầy, người dùng từ chối quyền hoặc ứng dụng bị ngắt.
5. **Phương pháp kiểm chứng:** test tự động, thủ công, thử nghiệm với người dùng, đo lường.
6. **Phạm vi và ngưỡng:** thiết bị, OS, tập dữ liệu, số lượt đo và mốc được dự án thống nhất.

Biểu diễn ngắn:

\[
\text{Điều kiện} + \text{Hành động} \Rightarrow \text{Kết quả kỳ vọng}
\]

| Yêu cầu mơ hồ | Thiếu gì? | Tiêu chí có thể kiểm chứng |
|---|---|---|
| “Ứng dụng lưu nhanh” | Nhanh với thiết bị nào, dữ liệu gì, bao nhiêu lượt? | Đo thời gian từ nhấn Lưu tới xác nhận ghi cục bộ, dưới ngưỡng do dự án chọn trên tập thiết bị và dữ liệu xác định. |
| “Màn hình đẹp trên mọi máy” | “Đẹp”, “mọi” không có định nghĩa đo | Trên ma trận thiết bị được hỗ trợ, nội dung quan trọng và hành động chính không bị cắt khi mở bàn phím, xoay máy hoặc tăng cỡ chữ. |
| “Xin quyền thân thiện” | Cảm nhận không được định nghĩa | Chỉ yêu cầu quyền camera khi người dùng chủ động chọn Chụp; nếu bị từ chối, giải thích giới hạn và giữ dữ liệu đã nhập. |
| “Người dùng dễ tìm nút Gửi” | Vị trí nút không chứng minh dễ tìm | Trong kịch bản thử khả dụng, đo tỷ lệ người tham gia hoàn thành nhiệm vụ mà không được gợi ý và phân tích các điểm nhầm lẫn. |
| “Không mất dữ liệu” | Chưa rõ dữ liệu nào được xem là đã lưu | Dữ liệu đã được xác nhận ghi bền vững còn tồn tại sau khi tiến trình bị kết thúc và ứng dụng mở lại. |

**Không tự đặt số để tuyên bố đạt chất lượng.** Nếu chưa có ngưỡng phù hợp, trước tiên xác định thước đo và tập thiết bị, lấy số liệu nền, rồi cùng chủ sản phẩm thống nhất mục tiêu. Những ngưỡng trong ví dụ bên dưới là giả định phục vụ học tập, không phải chuẩn bắt buộc của Android, iOS hoặc mọi ứng dụng.

### 4.1. Dùng Given–When–Then để mô tả hành vi

~~~gherkin
Feature: Lưu phiếu khi ngoại tuyến

  Scenario: Xác nhận đã lưu cục bộ
    Given nhân viên đã đăng nhập và đang nhập phiếu hợp lệ
      And thiết bị không có Internet
    When nhân viên nhấn "Lưu phiếu"
    Then phiếu được ghi bền vững vào nơi lưu trữ cục bộ
      And giao diện hiển thị "Đã lưu trên thiết bị - Chờ đồng bộ"
      And phiếu có thể mở lại từ danh sách
      And không hiển thị "Đã đồng bộ"

  Scenario: Khôi phục sau khi hệ điều hành kết thúc ứng dụng
    Given phiếu đã lưu cục bộ và đang chờ đồng bộ
    When tiến trình ứng dụng bị kết thúc
      And nhân viên mở lại ứng dụng
    Then phiếu vẫn tồn tại với nội dung đã lưu
      And trạng thái vẫn là "Chờ đồng bộ"
~~~

BDD giúp thiết kế, phát triển và QA thảo luận cùng một hành vi. Nó không tự động trở thành test thực thi: các bước phải được ánh xạ sang thao tác và kiểm tra dữ liệu tương ứng. Việc nhìn thấy nhãn “Đã lưu” không đủ nếu chưa xác minh ghi dữ liệu thành công.

### 4.2. Khi một tiêu chí chưa thể tự động hóa

Một số tiêu chí UX cần thử nghiệm với người dùng:

- “Người dùng phân biệt được đã lưu cục bộ với đã gửi máy chủ.”
- “Người dùng nhận ra đường sửa lỗi nhập sai.”
- “Người mới dùng tìm được nút tác vụ chính mà không được chỉ dẫn.”
- “Thông báo xin quyền dễ hiểu và làm rõ lợi ích.”

Đừng biến các phát biểu này thành “có nhãn”, “có icon” hoặc “bấm được nút” rồi xem là đã đạt. Hãy thiết kế nhiệm vụ thử nghiệm, ghi nhận cách người tham gia suy nghĩ/hành động, xác định tiêu chí đạt và diễn giải đúng giới hạn mẫu.

## 5. Bảng truy vết mẫu trên Android và iOS

Giả sử xây dựng ứng dụng **ghi nhận công việc của kỹ thuật viên hiện trường**: tạo phiếu, chụp ảnh và gửi kết quả. Ứng dụng chạy trên Android/iOS; người dùng thỉnh thoảng mất mạng, nhận cuộc gọi, phải thao tác nhanh trên màn hình nhỏ.

| Mã quyết định | Quyết định và lý do | Tiêu chí chấp nhận | Test và bằng chứng |
|---|---|---|---|
| **UX-01** | Lưu nháp trên thiết bị trước khi gửi để không mất dữ liệu | **AC-01.1:** mất mạng, lưu phiếu, mở lại app vẫn có phiếu | **TC-01.1-A:** offline → lưu → kết thúc tiến trình → mở lại; đối chiếu UI và dữ liệu |
| **UX-02** | Giải thích quyền camera khi người dùng thực sự cần chụp | **AC-02.1:** không tự hỏi quyền khi mới mở app; từ chối quyền có đường quay lại | **TC-02.1-A:** cài mới → chọn Chụp → từ chối → tiếp tục luồng phù hợp |
| **UX-03** | Bố cục biểu mẫu cuộn theo không gian hiện có | **AC-03.1:** trường đang nhập và nút Lưu không bị bàn phím hay safe area che khiến không thể thao tác | **TC-03.1-A:** màn hình hẹp, xoay ngang, phóng to chữ, mở bàn phím |
| **UX-04** | Hiển thị trạng thái đồng bộ rõ ràng | **AC-04.1:** phân biệt Chờ gửi, Đang gửi, Đã gửi và Cần xử lý; timeout không được báo thành công | **TC-04.1-A:** mô phỏng timeout, xem trạng thái theo từng bước |
| **UX-05** | Dễ thao tác một tay khi làm việc ngoài hiện trường | **AC-05.1:** vùng chạm và khoảng cách được đánh giá theo hướng dẫn nền tảng và bằng thử nghiệm thiết bị thật | **TC-05.1-A:** đo kích thước, ghi nhận thao tác nhầm |
| **UX-06** | Giữ tiến độ khi ứng dụng bị gián đoạn | **AC-06.1:** dữ liệu đã lưu không mất sau khi sang app khác hoặc bị kết thúc tiến trình | **TC-06.1-A:** chuyển app, nhận cuộc gọi thử, thay đổi hướng, tái mở app |
| **UX-07** | Dùng ảnh xem trước thay vì tải ảnh lớn ở danh sách | **AC-07.1:** cuộn danh sách ảnh không làm đứng thao tác trên thiết bị mục tiêu | **TC-07.1-A:** profile CPU, RAM và thời gian khung hình |
| **UX-08** | Lỗi có hướng khắc phục và giữ dữ liệu nhập | **AC-08.1:** lỗi dữ liệu nêu trường cần sửa; các trường hợp lệ vẫn còn | **TC-08.1-A:** nhập sai, nhận lỗi từ server, chỉnh sửa và gửi lại |

Bảng chỉ thể hiện liên kết cấp cao. Với mỗi hàng cần tài liệu chi tiết hơn về trạng thái, điều kiện thử, tập dữ liệu, phiên bản thiết kế, mức độ ưu tiên và kết quả kiểm thử theo từng bản build.

## 6. Phân tích sâu: trạng thái lưu và đồng bộ

### 6.1. Mô hình trạng thái người dùng nhìn thấy

~~~text
ĐANG CHỈNH SỬA : Chưa xác nhận lưu dữ liệu.
CHỜ ĐỒNG BỘ    : Đã lưu bền vững trên máy, máy chủ chưa xác nhận.
ĐANG GỬI       : Một lượt truyền dữ liệu đang thực hiện.
ĐÃ ĐỒNG BỘ     : Máy chủ xác nhận xử lý thành công.
CẦN XỬ LÝ      : Dữ liệu bị từ chối hoặc có xung đột cần giải quyết.
~~~

Mô hình trên là ví dụ. Sau timeout, **ĐANG GỬI** có thể quay về **CHỜ ĐỒNG BỘ**. Không được chuyển sang **ĐÃ ĐỒNG BỘ** chỉ vì request đã rời thiết bị; kết quả phải dựa trên xác nhận thực sự.

### 6.2. Chia một quyết định UX thành nhiều tiêu chí

| Tiêu chí | Dữ kiện đầu vào/điều kiện | Kết quả cần chứng minh |
|---|---|---|
| **AC-01.1: xác nhận lưu đúng thời điểm** | Mất mạng → nhập phiếu → nhấn Lưu | Chỉ báo lưu thành công sau khi giao dịch cục bộ thành công |
| **AC-01.2: khôi phục** | Phiếu chờ đồng bộ → kết thúc tiến trình → mở lại | Dữ liệu và trạng thái chờ được khôi phục |
| **AC-01.3: tránh gửi trùng** | Server đã xử lý nhưng phản hồi bị mất → gửi lại | Không tạo hai hiệu lực nghiệp vụ; phối hợp mã thao tác ổn định và xử lý lặp ở server |
| **AC-01.4: lỗi có hướng sửa** | API từ chối do trường không hợp lệ | Giữ dữ liệu, chỉ ra nguyên nhân sửa được và cho phép thử lại |
| **AC-01.5: không ghi đè khi xung đột** | Phiếu bị sửa trên server trong thời gian offline | Giữ bản sửa cục bộ; có cơ chế hợp nhất hoặc giải quyết xung đột |

Ví dụ kịch bản cho AC-01.3:

~~~gherkin
Scenario: Máy chủ đã tạo phiếu nhưng điện thoại không nhận phản hồi
  Given phiếu đã lưu cục bộ với mã thao tác bất biến
    And máy chủ đã xử lý thao tác đó
    And kết nối bị cắt trước khi điện thoại nhận phản hồi
  When ứng dụng gửi lại thao tác sau khi có kết nối
  Then máy chủ không tạo thêm bản ghi nghiệp vụ trùng
    And ứng dụng đối chiếu được trạng thái cuối cùng với máy chủ
    And người dùng không thấy hai phiếu giống nhau
~~~

UI test có thể phát hiện hai phiếu xuất hiện, nhưng chưa đủ chứng minh hệ thống không có hai bản ghi ở server. Vì vậy cần kiểm tra ở tầng API hoặc cơ sở dữ liệu thử cùng với giao diện. Kết quả kiểm thử phải tránh tiết lộ dữ liệu cá nhân, token hoặc ảnh thật của người dùng.

### 6.3. Xác minh người dùng hiểu trạng thái

Nhóm đặt giả thuyết: “Người dùng hiểu 'Chờ đồng bộ' nghĩa là dữ liệu chưa chắc đã có trên máy chủ.”

Thiết kế một bài thử ngắn:

1. Đưa màn hình phiếu có trạng thái “Chờ đồng bộ” cho người tham gia mà chưa giải thích thuật ngữ.
2. Hỏi: “Nếu bạn đổi sang một điện thoại khác ngay bây giờ, phiếu này đã chắc chắn có trên máy chủ chưa?”
3. Đề nghị họ chọn thao tác tiếp theo khi còn mất mạng.
4. Ghi nhận lời giải thích, thao tác và điểm nhầm lẫn.
5. Nếu người tham gia cho rằng phiếu đã gửi, thử cách viết rõ hơn rồi kiểm tra lại.

**Bằng chứng kỹ thuật** trả lời “hệ thống có bảo toàn phiếu không?”. **Bằng chứng khả dụng** trả lời “người dùng có hiểu điều đang xảy ra không?”. Để chấp nhận trải nghiệm, cả hai đều quan trọng.

## 7. Quyết định UX về màn hình và tương tác

### 7.1. Bố cục thích ứng theo diện tích thực

Quyết định: bố cục biểu mẫu phải dựa vào không gian màn hình hiện có, không giả định một kích thước cố định.

Tiêu chí kiểm thử minh họa:

- Trên kích thước màn hình thuộc phạm vi hỗ trợ, nhãn, giá trị và nút hành động chính vẫn hiển thị hoặc có thể truy cập bằng cuộn hợp lý.
- Khi bàn phím ảo mở, ô đang nhập và thao tác xác nhận không bị che khiến người dùng không thể hoàn thành.
- Khi tăng cỡ chữ hệ thống, nội dung thiết yếu có thể xuống dòng, không bị cắt.
- Khi xoay màn hình hoặc thay đổi kích thước cửa sổ, dữ liệu đã nhập không mất.
- Thanh trạng thái, vùng camera, thanh điều hướng và vùng an toàn không che nội dung quan trọng.

Các kiểm thử cần bao gồm điện thoại nhỏ, điện thoại phổ biến và cấu hình màn hình lớn/tablet nếu sản phẩm hỗ trợ. Android có các cơ chế window insets và bố cục theo kích thước; iOS có safe area và Dynamic Type. Dù dùng Flutter/React Native, vẫn phải xác minh trên cả hai hệ điều hành vì bàn phím, cử chỉ và vùng hệ thống khác nhau.

### 7.2. Kích thước chạm và hành vi một tay

Quyết định: hành động thường dùng phải dễ chạm và ít thao tác nhầm.

Tiêu chí có thể kiểm tra theo hai lớp:

- **Thiết kế:** vùng chạm đáp ứng hướng dẫn nền tảng được dự án áp dụng, khoảng cách các mục đủ phân biệt và hành động nguy hiểm có xác nhận phù hợp.
- **Thực nghiệm:** người dùng mục tiêu thao tác được trong hoàn cảnh thực tế; ghi nhận số lần nhấn nhầm, cần trợ giúp và thời gian hoàn thành.

Kích thước theo guideline giúp thiết lập cơ sở kỹ thuật nhưng không tự chứng minh người dùng đang đeo găng, cầm máy một tay hoặc bị rung xe có thể thao tác tốt. Những điều kiện đó cần kiểm thử thực tế nếu thuộc bối cảnh sử dụng mục tiêu.

### 7.3. Điều hướng và thao tác quay lại

Quyết định: người dùng có thể lùi, sửa hoặc thoát một luồng mà không vô tình mất thông tin.

Tiêu chí minh họa:

- Chạm Back theo cơ chế Android hoặc thao tác quay lại theo iOS đưa về màn hình phù hợp với luồng.
- Nếu còn thay đổi chưa lưu, ứng dụng có chiến lược lưu nháp hoặc cảnh báo đúng mức; không làm mất dữ liệu âm thầm.
- Khi một modal xuất hiện, người dùng có thể đóng và trở lại đúng vị trí, không bị kẹt.
- Điều hướng sâu qua thông báo/đường dẫn mở tới màn hình phù hợp sau khi xử lý trạng thái đăng nhập và dữ liệu.

Không nên áp đặt cùng một cử chỉ đặc thù cho mọi nền tảng; tiêu chí tập trung vào **mục tiêu và sự an toàn của hành vi**, đồng thời kiểm tra cách hệ điều hành thực hiện điều hướng.

## 8. Quyết định UX về khả năng tiếp cận

Quyết định: chức năng chính phải dùng được qua trình đọc màn hình, cỡ chữ lớn và khi người dùng không thể phân biệt trạng thái chỉ qua màu sắc.

Tiêu chí có thể kiểm tra:

1. Điều khiển chính có **tên, vai trò, trạng thái** phù hợp để TalkBack trên Android và VoiceOver trên iOS đọc được.
2. Cảnh báo lỗi có văn bản rõ, gắn với trường gây lỗi; không dùng duy nhất màu đỏ hay biểu tượng không nhãn.
3. Thứ tự focus tương ứng với trật tự thao tác; hộp thoại không làm focus đi lạc hoặc kẹt.
4. Tăng cỡ chữ không che thông tin cần thiết hoặc khiến nút thao tác biến mất.
5. Vùng chạm và khoảng cách đáp ứng chuẩn mà tổ chức yêu cầu, đồng thời được thử trên thiết bị thật.

**Phương pháp xác minh:** quét tự động các lỗi có thể phát hiện bằng semantics, kiểm tra thủ công với TalkBack/VoiceOver, thử phóng to chữ, chế độ tương phản và quan sát người dùng có nhu cầu trợ năng khi có thể.

Nếu dự án yêu cầu tuân thủ một tiêu chuẩn như WCAG ở mức cụ thể, cần ghi phiên bản, mức đạt và những tiêu chí áp dụng; không tuyên bố “đạt accessibility” khi chưa có phạm vi và bằng chứng. Công cụ tự động chỉ phát hiện một phần vấn đề, đặc biệt khó đánh giá tính dễ hiểu và trật tự đọc qua ảnh chụp.

## 9. Quyết định UX về quyền truy cập và bảo mật

### 9.1. Yêu cầu quyền tại thời điểm có ích

Quyết định: ứng dụng chỉ xin camera sau khi người dùng chọn chức năng chụp ảnh; có giải thích mục đích cần quyền và đường thoát khi từ chối.

~~~gherkin
Scenario: Từ chối quyền camera nhưng không mất biểu mẫu
  Given ứng dụng chưa được cấp quyền camera
    And người dùng đã nhập tiêu đề và mô tả phiếu
  When người dùng chọn "Chụp ảnh"
    And hệ điều hành trả kết quả từ chối quyền
  Then ứng dụng hiển thị thông tin phù hợp về giới hạn chụp
    And vẫn giữ tiêu đề và mô tả đã nhập
    And người dùng có thể quay lại biểu mẫu
    And ứng dụng không liên tục yêu cầu quyền trong một vòng lặp
~~~

Ca kiểm thử cần xét tình trạng quyền: chưa yêu cầu, đã từ chối, đã cấp, quyền giới hạn hoặc chỉ có thể đổi tại Settings tùy hệ điều hành/phiên bản. Android và iOS có quy tắc cấp, hỏi lại và chọn ảnh khác nhau; không nên buộc cả hai hiển thị chính xác cùng hộp thoại hệ thống.

Nếu ảnh là thông tin bắt buộc theo nghiệp vụ, việc từ chối quyền có thể khiến phiếu **chưa đủ điều kiện hoàn tất**. Tiêu chí đúng là giữ dữ liệu và giải thích đường tiếp tục, không phải ép hệ thống chấp nhận phiếu thiếu ảnh.

### 9.2. Quyền riêng tư là một phần của trải nghiệm

Quyết định UX: giải thích vì sao cần vị trí/camera, trạng thái chia sẻ, thời điểm có thể thu hồi quyền và nội dung nào sẽ được gửi.

Kiểm thử gồm:

- Từ chối quyền không làm lộ dữ liệu hoặc khiến ứng dụng rơi vào trạng thái lỗi vô nghĩa.
- Chỉ thu thập thông tin thật sự cần cho tác vụ.
- Dữ liệu nhạy cảm không xuất hiện trong nhật ký, ảnh chụp kiểm thử được chia sẻ hoặc thông báo khóa màn hình ngoài chính sách sản phẩm.
- Sau đăng xuất/đổi tài khoản, dữ liệu cục bộ và outbox được xử lý theo chính sách tránh lộ dữ liệu chéo.
- Nội dung xin quyền, chú thích và hành vi khớp với việc ứng dụng thực sự sử dụng dữ liệu.

Những yêu cầu này có cả phần UX, bảo mật và dữ liệu; cần phối hợp kiểm thử chức năng, quyền và các đường lỗi.

## 10. Quyết định UX về mạng và vòng đời ứng dụng

### 10.1. Trạng thái tải, rỗng, lỗi và ngoại tuyến

Không chỉ có “thành công” hoặc “thất bại”. Một màn hình danh sách có các trạng thái khác nhau:

| Trạng thái | Phản hồi UX phù hợp | Tiêu chí có thể kiểm tra |
|---|---|---|
| Đang tải lần đầu | Chỉ ra đang xử lý; tránh khóa thao tác không cần thiết | Người dùng nhận biết tiến trình; có kết quả hoặc đường xử lý khi thất bại |
| Kết quả rỗng hợp lệ | Mô tả chưa có dữ liệu, gợi ý bước tiếp theo | Không hiển thị nhầm lỗi mạng |
| Mạng bị ngắt | Hiện dữ liệu cục bộ phù hợp với nhãn trạng thái | Không mạo nhận dữ liệu cũ là dữ liệu đã cập nhật |
| Gửi biểu mẫu timeout | Chờ đồng bộ hoặc trạng thái chưa xác định theo thiết kế | Không tự gắn nhãn “Đã gửi”; tránh gửi lặp gây trùng |
| Xác thực hết hạn | Hướng dẫn đăng nhập lại khi cần | Không xóa dữ liệu đã lưu hoặc hiển thị thông tin nhạy cảm |
| Dữ liệu bị từ chối | Chỉ ra lỗi sửa được và giữ nội dung | Người dùng có thể sửa và thử gửi lại |
| Tác vụ không được phép | Giải thích giới hạn và đường quay lại | Không mắc kẹt trong spinner hoặc vòng lặp hộp thoại |

Ví dụ tiêu chí “có spinner” quá hẹp. Người dùng cần biết **mình có thể làm gì tiếp** và **dữ liệu đã an toàn tới đâu**. Spinner không chứng minh bất kỳ điều nào trong hai việc ấy.

### 10.2. Khi hệ điều hành giới hạn tác vụ nền

Quyết định: ứng dụng giữ trạng thái giao dịch bền vững và đồng bộ khi có điều kiện phù hợp; không hứa “chắc chắn gửi trong năm phút” khi app đã bị đưa xuống nền.

Tiêu chí:

- Khi người dùng đã được xác nhận lưu, dữ liệu nghiệp vụ không mất dù app bị tắt hoặc tiến trình bị thu hồi.
- Khi tác vụ đang chờ, màn hình hiển thị trạng thái có thể hiểu được.
- Sau khi có cơ hội chạy hợp lệ, ứng dụng tiếp tục đồng bộ theo thiết kế mà không làm trùng thao tác.
- Nếu việc gửi cần thực hiện trước hạn nghiệp vụ, luồng phải có thông báo, xử lý dự phòng hoặc cơ chế server phù hợp; không dựa vào một timer trong tiến trình.

Android có các cơ chế lập lịch như WorkManager; iOS hỗ trợ những loại công việc nền tương ứng qua BGTaskScheduler hay background URLSession. Cả hai có thể trì hoãn công việc vì pin, ưu tiên hệ thống và điều kiện tài nguyên. Vì thế tiêu chí UX phải nói về **tính trung thực của trạng thái và khả năng phục hồi**, thay vì kỳ vọng hệ điều hành chạy đúng lịch tùy ý.

### 10.3. Kiểm tra khôi phục sau gián đoạn

Bộ ca kiểm thử nên có:

- Chuyển ứng dụng vào nền rồi quay lại.
- Nhận cuộc gọi thử hoặc chuyển sang ứng dụng khác khi đang nhập.
- Xoay màn hình, thay đổi kích thước cửa sổ khi phù hợp.
- Kết thúc tiến trình sau khi đã lưu nhưng chưa gửi.
- Mất mạng trong lúc gửi; khôi phục mạng sau đó.
- Bộ nhớ lưu trữ gần đầy khiến thao tác lưu thất bại.

Điểm kiểm tra quan trọng là phân biệt dữ liệu **đã lưu bền vững** với thay đổi **chưa xác nhận lưu**. Nếu sản phẩm muốn tự khôi phục cả thay đổi chưa lưu, đó là một quyết định UX/kiến trúc bổ sung cần tiêu chí và kiểm thử riêng.

## 11. Liên kết quyết định UX với hiệu năng, pin và tài nguyên

Một ứng dụng có bố cục đúng nhưng phản hồi chậm hoặc nóng máy vẫn gây trải nghiệm kém. Tuy nhiên chỉ số phải có ngữ cảnh.

Ví dụ quyết định: danh sách dùng ảnh thumbnail, tải từng trang và không giải mã đồng thời toàn bộ ảnh gốc.

Tiêu chí có thể đo:

- Trên thiết bị đại diện thuộc nhóm cấu hình thấp được hỗ trợ, cuộn danh sách dữ liệu thử không làm ứng dụng mất phản hồi ngoài ngưỡng dự án.
- Mức dùng RAM, độ trễ khung hình và thời gian phản hồi được ghi theo kịch bản và phiên bản ứng dụng.
- Không tiếp tục gọi mạng hoặc cập nhật vị trí quá thường xuyên khi người dùng đã kết thúc phiên cần chức năng đó.
- Khi bộ nhớ lưu trữ đầy, ứng dụng không báo thành công nếu ghi dữ liệu thất bại.

Để so sánh công bằng, ghi rõ thiết bị, OS, pin/chế độ tiết kiệm, điều kiện mạng, số lượng ảnh, kích thước dữ liệu, thời gian dùng và công cụ đo. Android Studio Profiler/Perfetto và Xcode Instruments giúp quan sát CPU, RAM, khung hình hoặc năng lượng tùy khả năng công cụ.

**Một con số từ điện thoại cao cấp trên Wi-Fi ổn định không thể đại diện mọi thiết bị hỗ trợ.** Ngưỡng cần do nhóm sản phẩm quyết định trên cơ sở dữ liệu, người dùng mục tiêu và các giới hạn được chấp nhận.

## 12. Chọn đúng phương pháp kiểm thử

| Cách kiểm thử | Trả lời tốt câu hỏi nào? | Giới hạn |
|---|---|---|
| **Rà soát thiết kế** | Bố cục, tính nhất quán, trạng thái và lối thoát đã được mô tả chưa? | Không chứng minh hành vi khi mất mạng thực tế |
| **Usability test với người thật** | Người dùng có tìm thấy, hiểu, tin tưởng và hoàn thành nhiệm vụ không? | Không bao phủ đầy đủ lỗi API và tính toàn vẹn dữ liệu |
| **Unit test** | Quy tắc xác thực, chuyển trạng thái và xử lý lỗi đúng không? | Không nói người dùng có hiểu giao diện không |
| **Integration test** | UI, database, API và kho tệp phối hợp đúng không? | Không tự chứng minh trải nghiệm trên mọi cấu hình thiết bị |
| **UI test tự động** | Đường đi, nút, nhãn và các trạng thái hồi quy có vận hành không? | Không chứng minh được tính dễ hiểu hoặc cảm nhận |
| **Thủ công trên máy thật** | Bàn phím, vùng an toàn, camera, quyền, cảm ứng, vòng đời và trợ năng hoạt động thế nào? | Tốn công lặp lại ở phạm vi lớn |
| **Đo hiệu năng** | Độ trễ, khung hình, tài nguyên, pin có đạt ngưỡng không? | Không cho biết vì sao người dùng hiểu sai thông điệp |
| **Theo dõi sau phát hành** | Luồng thực tế có lỗi, bỏ dở hay chậm bất thường không? | Khó suy ra nguyên nhân UX nếu thiếu bối cảnh/khảo sát |

### 12.1. Thiết kế nhiệm vụ usability test không dẫn dắt

Câu dẫn dắt: “Hãy nhấn nút Lưu màu xanh dưới cùng để lưu phiếu.”

Câu phù hợp hơn: “Bạn đã ghi xong phiếu nhưng không có Internet. Hãy làm sao để lần sau có thể mở lại phiếu.”

Trong bài thử, ghi nhận:

1. Người tham gia có hoàn thành đúng mục tiêu hay không.
2. Có cần gợi ý hoặc trợ giúp không.
3. Ở đâu họ dừng, đoán sai, quay lại, chạm nhầm.
4. Họ hiểu ý nghĩa trạng thái cuối cùng ra sao.
5. Họ thao tác khác nhau như thế nào theo kinh nghiệm và điều kiện sử dụng.

Một mẫu nhỏ có thể hữu ích để tìm lỗi định tính, nhưng không đủ cơ sở để công bố tỷ lệ thành công đại diện toàn bộ người dùng. Mọi kết luận cần nêu số người, cách tuyển chọn, điều kiện nghiên cứu và giới hạn suy luận.

### 12.2. Ma trận thiết bị theo rủi ro

| Nhóm thiết bị/điều kiện | Android | iOS | Mục đích |
|---|---|---|---|
| Điện thoại màn hình nhỏ | Thiết bị hoặc emulator nhỏ | iPhone cỡ nhỏ còn hỗ trợ | Phát hiện chữ/nút bị che |
| Thiết bị đại diện người dùng | Điện thoại theo phân bố thiết bị mục tiêu | iPhone theo phân bố thiết bị mục tiêu | Kiểm tra luồng chính |
| Cỡ chữ lớn, trợ năng | Tăng cỡ chữ, TalkBack | Dynamic Type, VoiceOver | Kiểm tra khả năng tiếp cận |
| Mất mạng / mạng chậm | Mô phỏng và thử thực tế | Mô phỏng và thử thực tế | Lưu, tải, retry, trạng thái lỗi |
| Vòng đời ứng dụng | Nền/foreground, thay đổi Activity và kết thúc tiến trình | Scene/background, khôi phục | Bảo toàn dữ liệu và tiến độ |
| Cấu hình thấp/phiên dài | Máy phổ thông được hỗ trợ | Đời máy cũ còn hỗ trợ | RAM, nhiệt, pin và độ mượt |

Nếu hỗ trợ tablet, màn hình gập, nhiều cửa sổ hay thiết bị đặc thù, bổ sung các mục tương ứng. Một codebase chung không bảo đảm hành vi giống nhau giữa Android và iOS, đặc biệt về quyền, bàn phím, điều hướng và chạy nền.

## 13. Đặt thước đo và ngưỡng có trách nhiệm

### 13.1. Chỉ số theo kết quả thực của người dùng

| Chỉ số | Cách hiểu | Lưu ý khi đo |
|---|---|---|
| **Tỷ lệ hoàn thành nhiệm vụ** | Số lượt hoàn thành đúng mục tiêu / tổng lượt hợp lệ | Định nghĩa rõ thành công, thất bại, bỏ cuộc |
| **Thời gian hoàn thành** | Từ điểm bắt đầu đến hoàn thành nhiệm vụ | Không bỏ qua lượt thất bại hoặc trộn điều kiện không tương đương |
| **Tỷ lệ thao tác nhầm** | Lượt có thao tác sai theo định nghĩa trước / tổng lượt quan sát | Không xem mọi lần Back là lỗi |
| **Khả năng phục hồi sau lỗi** | Người dùng có sửa được và tiếp tục không? | Đo cả đường sửa, không chỉ số lượng thông báo lỗi |
| **Độ trễ phản hồi có ý nghĩa** | Từ hành động tới phản hồi hoặc kết quả người dùng quan sát được | Không chỉ đo thời gian mạng/API |
| **Tỷ lệ đồng bộ thành công** | Thao tác được server xác nhận / tập thao tác đủ điều kiện | Nêu rõ mẫu số, thời hạn và trạng thái chờ |
| **Hiểu đúng thông báo** | Người dùng giải thích chính xác ý nghĩa trạng thái | Cần nghiên cứu/ngữ cảnh, không chỉ kiểm tra chuỗi nhãn |

Chỉ số có thể đẹp mà trải nghiệm vẫn sai nếu mẫu số bị chọn lệch. Ví dụ tỷ lệ gửi thành công “99%” tính trên các request đã phát đi sẽ bỏ sót những phiếu chưa bao giờ được đưa vào hàng đợi gửi. Vì thế phải gắn chỉ số với mục tiêu người dùng và tính toàn vẹn của quá trình.

### 13.2. Ví dụ về ngưỡng do dự án giả định

Giả sử nhóm sản phẩm **tạm đặt cho dự án mẫu**:

- Trong phiên nghiên cứu khám phá, ít nhất **8/10 người tham gia** lưu được phiếu ngoại tuyến mà không có gợi ý.
- Trên tập thiết bị và dữ liệu thử đã định nghĩa, **p95 thời gian từ nhấn Lưu đến xác nhận ghi cục bộ không vượt 1 giây**.
- Trong tất cả kịch bản API timeout của bộ test, **không có ca nào** hiển thị “Đã đồng bộ” khi chưa nhận xác nhận.
- Trong ma trận thiết bị đã cam kết hỗ trợ, nút Lưu luôn có thể thao tác được khi bàn phím mở và cỡ chữ tăng.

Các ngưỡng trên **không phải chuẩn chính thức hay mục tiêu chung**. Cần được kiểm tra tính khả thi, thống nhất với chủ sản phẩm và điều chỉnh theo loại dữ liệu, thiết bị, người dùng. Mốc 8/10 trên mẫu nhỏ chỉ giúp quyết định bước cải thiện tiếp theo, không có nghĩa “80% toàn bộ người dùng thành công”. Với p95, phải nêu số lượt đo, cách lọc dữ liệu và phân bố; p95 không bảo đảm mọi lượt đều đạt.

### 13.3. Chỉ số bảo vệ (guardrail)

Tối ưu một chỉ số có thể làm hỏng yếu tố khác:

- Báo “Đã gửi” sớm để giảm thời gian chờ → nhanh hơn nhưng thông báo không trung thực.
- Cắt bớt bước kiểm tra dữ liệu → giảm thao tác nhưng tăng phiếu sai.
- Xin quyền thông báo liên tục → tăng tỷ lệ cho phép nhưng gây phiền hoặc mất niềm tin.
- Đẩy toàn bộ ảnh lên server ngay → đơn giản hóa UI nhưng tăng pin, dữ liệu mạng và nguy cơ timeout.

Do đó mỗi quyết định UX cần cả **chỉ số chính** và **giới hạn không được vi phạm**, chẳng hạn tăng tốc độ lưu trong khi vẫn giữ bất biến “không báo đã lưu trước khi dữ liệu được ghi thành công”.

## 14. Lưu quyết định, kế hoạch kiểm thử và bằng chứng

Một bản ghi quyết định có thể biểu diễn dưới dạng cấu trúc để quản lý xuyên suốt phát triển:

~~~yaml
id: UX-01
feature: Lưu phiếu hiện trường
user_need: Không mất phiếu đã nhập khi mất mạng hoặc bị gián đoạn
decision: Ghi bền vững cục bộ và hiển thị trạng thái chờ đồng bộ
rationale: Người dùng thường làm việc ở nơi tín hiệu yếu
assumptions:
  - Người dùng cần xem lại phiếu chưa gửi
  - Máy chủ xử lý yêu cầu trùng dựa trên mã thao tác
acceptance_criteria:
  - AC-01.1: Không mất phiếu sau khi đã báo lưu thành công
  - AC-01.2: Không hiển thị đã đồng bộ trước xác nhận máy chủ
test_cases:
  - TC-01.1-A: Mất mạng + lưu + kết thúc tiến trình + mở lại
  - TC-01.2-A: Timeout sau khi máy chủ xử lý
platforms: [Android, iOS]
evidence:
  - Kết quả test tự động theo build
  - Biên bản kiểm thử thủ công trên thiết bị thật
review_triggers:
  - Thay đổi cơ chế lưu hoặc gửi
  - Thay đổi nhãn trạng thái
  - Bổ sung OS hoặc nhóm thiết bị hỗ trợ
~~~

Đây là **mẫu tài liệu minh họa**, không phải cấu hình bắt buộc hay kết quả kiểm thử có thật. Trong thực tế, các mã liên kết đến công cụ quản lý yêu cầu, bản thiết kế, hệ thống CI và báo cáo test.

### 14.1. Chu trình phối hợp nhóm

1. **Khám phá:** xác định người dùng, nhiệm vụ, bối cảnh màn hình, mạng, pin và quyền.
2. **Đề xuất:** thiết kế lựa chọn UX, giải thích lý do; kỹ thuật đánh giá khả thi trên Android/iOS.
3. **Đặc tả:** viết tiêu chí cho luồng thành công, trạng thái lỗi, phục hồi, trợ năng và giả thuyết cần nghiên cứu.
4. **Lên kế hoạch:** QA chọn các tầng test, thiết bị, dữ liệu và bằng chứng.
5. **Triển khai:** kỹ thuật phát triển theo tiêu chí, cập nhật yêu cầu nếu phát hiện ràng buộc nền tảng.
6. **Xác minh:** kiểm thử tự động/thủ công, thu dữ liệu, ghi thiết bị, OS, build và kết quả.
7. **Quyết định phát hành:** chấp nhận, sửa hoặc lùi phạm vi theo mức tác động của tiêu chí chưa đạt.
8. **Theo dõi:** đối chiếu dữ liệu sau phát hành với giả thuyết ban đầu, mở vòng cải tiến tiếp theo.

Nếu đổi tên nút “Lưu” thành “Lưu và gửi”, không chỉ cần cập nhật bản thiết kế. Nhóm phải rà soát ý nghĩa nghiệp vụ khi mất mạng, thông báo chờ đồng bộ, ca chống gửi trùng và nghiên cứu xem người dùng có hiểu nhãn mới không.

### 14.2. Chứng cứ đủ để lặp lại phép kiểm

Một báo cáo “PASS” cần nêu đủ phạm vi. Ví dụ **giả định minh họa**:

~~~text
Test case  : TC-01.1-A
Result     : PASS (lượt kiểm thử ví dụ)
Build      : 2.4.0-test
Platform   : Android, thiết bị A, OS đã ghi
Network    : Offline từ trước khi nhấn Lưu
Test data  : Phiếu TEST-042, hai ảnh thử
Steps      : Lưu -> kết thúc tiến trình -> mở lại -> tìm phiếu
Expected   : Phiếu tồn tại, CHỜ ĐỒNG BỘ, nội dung không đổi
Observed   : Như kỳ vọng; dữ liệu cục bộ được đối chiếu
Evidence   : Video nội bộ và kết quả môi trường thử
~~~

Nếu có ảnh hoặc log, cần tránh chứa dữ liệu cá nhân, token, thông tin vị trí thật và những thông tin không cần cho mục đích kiểm chứng. Một kết quả PASS trên Android không mặc nhiên là bằng chứng PASS trên iOS.

## 15. Những lỗi phổ biến

**Chỉ so khớp pixel với bản thiết kế.** Giao diện đúng hình vẫn có thể mất dữ liệu, khó dùng với bàn phím và sai trạng thái khi offline. Kiểm thử hành vi trong bối cảnh thật.

**Tiêu chí chỉ có đường đi thành công.** Nếu không thử từ chối quyền, timeout, xung đột, pin yếu, lỗi lưu và khôi phục vòng đời, phần lớn rủi ro di động còn nguyên.

**Viết theo tên hàm hoặc framework.** “Phải dùng WorkManager” là một ràng buộc triển khai Android, không phải mô tả nhu cầu UX trên cả Android và iOS. Cần viết hành vi người dùng trước, rồi đặc tả giải pháp kỹ thuật từng nền tảng khi cần.

**Nhầm nhãn hiển thị với sự thật nghiệp vụ.** Toast “Đã lưu” không chứng minh DB đã ghi; spinner “Đang gửi” không chứng minh server đang xử lý.

**Giả định tự động hóa chứng minh người dùng hiểu.** UI test thấy nút không cho biết người dùng tìm được, hiểu hay tin tưởng vào nút ấy.

**Đo hiệu năng không có bối cảnh.** Thời gian API tốt trên Wi-Fi không đại diện cho thiết bị phổ thông dùng mạng yếu; luôn ghi môi trường và mẫu số.

**Dùng ngưỡng tùy ý rồi gọi là chuẩn.** Chọn ngưỡng theo dữ liệu nền, yêu cầu nghiệp vụ và thiết bị mục tiêu; ghi rõ tính giả định nếu chưa phê duyệt.

**Không cập nhật test khi thiết kế đổi.** Mất liên kết giữa UX và test dẫn đến ca hồi quy “xanh” nhưng kiểm tra yêu cầu cũ.

## 16. Bài tập thực hành

**Tình huống:** một ứng dụng ghi nhận sự cố cho nhân viên bảo trì trên Android và iOS. Người dùng tạo phiếu có tiêu đề, mô tả và ảnh. Phiếu có thể lưu khi ngoại tuyến; nhân viên hay thao tác khi đeo găng và đôi khi bị gián đoạn bởi cuộc gọi. Bản thiết kế hiện tại đặt nút Lưu ở cuối biểu mẫu, hiển thị spinner trong khi gọi API và báo “Thành công” khi nhận phản hồi từ máy chủ.

Hãy thực hiện:

1. Đề xuất **ba quyết định UX** có lý do rõ, giải quyết vấn đề màn hình, trạng thái mạng, quyền camera, trợ năng hoặc gián đoạn.
2. Với mỗi quyết định, viết ít nhất **hai tiêu chí chấp nhận** có điều kiện và kết quả quan sát được.
3. Viết **một kịch bản Given–When–Then** có thể thực thi trên Android và iOS; nêu những nhánh cần kiểm tra riêng theo OS.
4. Chọn một giả thuyết về **tính dễ dùng** không chứng minh được chỉ bằng UI test, rồi mô tả nhiệm vụ nghiên cứu với người thật và bằng chứng cần thu.
5. Lập bảng truy vết có mã quyết định, mã tiêu chí, mã test, loại bằng chứng và tiêu chí nào phải đạt trước phát hành.

### Gợi ý tự đối chiếu

| Quyết định | Một tiêu chí tham khảo | Phép kiểm |
|---|---|---|
| **UX-A: lưu trước trên máy** | Offline, bấm Lưu, dữ liệu ghi bền vững; mở lại app vẫn tồn tại | UI + kiểm tra dữ liệu và khôi phục |
| **UX-B: phân biệt đã lưu/đã gửi** | Timeout không được tự hiển thị “Đã gửi”; có đường xử lý tiếp | Giả lập lỗi mạng + nghiên cứu mức hiểu thông báo |
| **UX-C: hành động chính dễ chạm** | Nút không bị che do bàn phím; vùng chạm phù hợp phạm vi thiết bị | Kiểm thử bố cục, quan sát chạm nhầm |

Kịch bản mẫu:

~~~gherkin
Scenario: Khôi phục phiếu sau khi bị kết thúc tiến trình
  Given thiết bị ngoại tuyến
    And người dùng nhập phiếu hợp lệ
  When người dùng nhấn "Lưu trên thiết bị"
    And ứng dụng xác nhận đã ghi bền vững
    And tiến trình ứng dụng bị kết thúc
    And người dùng mở lại ứng dụng
  Then phiếu và ảnh đã lưu vẫn có thể xem lại
    And trạng thái là "Chờ đồng bộ"
    And ứng dụng không hiển thị "Đã gửi"
~~~

Cần kiểm chứng ảnh thực sự đã được lưu ở nơi bền vững; một ô ảnh placeholder còn trên giao diện không chứng minh tệp ảnh còn tồn tại. Nếu ảnh chưa ghi thành công, app không được báo đã hoàn tất lưu toàn bộ phiếu.

Với giả thuyết “người dùng hiểu Chờ đồng bộ”, đưa màn hình có trạng thái đó mà không giải thích trước, yêu cầu họ nói liệu dữ liệu có trên máy chủ chưa và họ sẽ làm gì tiếp. Ghi nhận lỗi diễn giải, không chỉ đếm số nút được chạm.

**Đánh giá bài làm** dựa trên quan hệ nhu cầu → quyết định → tiêu chí → kiểm thử; bao phủ trường hợp lỗi; phân biệt bằng chứng kỹ thuật với quan sát người dùng; và kiểm tra trên cả hai hệ điều hành.

## 17. Checklist trước khi bàn giao một chức năng

- [ ] Đã xác định người dùng mục tiêu, nhiệm vụ và bối cảnh thiết bị thực tế.
- [ ] Mỗi quyết định UX quan trọng có lý do và mã truy vết.
- [ ] Mỗi trạng thái tải, rỗng, thành công, lỗi, offline, không có quyền hoặc khôi phục đều có tiêu chí tương ứng.
- [ ] Tiêu chí xác định rõ điều kiện, hành động và kết quả quan sát được.
- [ ] Đã phân biệt tiêu chí chức năng với giả thuyết cần thử nghiệm khả dụng.
- [ ] Đã chọn phương pháp kiểm chứng, ma trận thiết bị và bằng chứng theo rủi ro.
- [ ] Đã kiểm thử bàn phím, cỡ chữ, trợ năng, quyền bị từ chối, mất mạng và vòng đời trong phạm vi sản phẩm.
- [ ] Đã đối chiếu những trạng thái quan trọng với dữ liệu thực tế, không chỉ dựa vào nhãn giao diện.
- [ ] Các chỉ số có mẫu số, điều kiện đo và ngưỡng được thống nhất.
- [ ] Có bằng chứng trên Android **và** iOS cho những luồng trọng yếu.
- [ ] Khi thiết kế thay đổi, tiêu chí và ca kiểm thử liên quan đã được rà soát và chạy lại.

**Nguyên tắc áp dụng:** một quyết định UX đủ chín để triển khai và phát hành khi nhóm hiểu nó phục vụ ai, hành vi nào sẽ chứng minh nó đúng, điều kiện nào có thể khiến nó thất bại, và bằng chứng nào cần thu để cải tiến. Điều này đặc biệt quan trọng với ứng dụng di động vì màn hình, quyền truy cập, mạng, pin, tài nguyên và vòng đời hệ điều hành đều nằm ngoài khả năng kiểm soát tuyệt đối của giao diện.
