# Mô hình luồng nghiệp vụ, nhánh thay thế và ngoại lệ

Trong **VALIDATION_TESTING_TEST_DESIGN**, mô hình hóa hành vi giúp chuyển yêu cầu và quy tắc nghiệp vụ thành những luồng có thể quan sát, phân tích và kiểm thử. Một luồng nghiệp vụ mô tả ai thực hiện việc gì, hành động diễn ra trong điều kiện nào, hệ thống rẽ nhánh ra sao và kết thúc ở trạng thái nào. Khi mô hình thể hiện cả luồng chính, nhánh thay thế và ngoại lệ, người thiết kế kiểm thử có thể xác định các đường đi cần kiểm tra thay vì chỉ kiểm thử một kịch bản thành công.

Mục tiêu của bài học là giúp người học:

- Xây dựng mô hình luồng nghiệp vụ từ yêu cầu, quy tắc và tiêu chí chấp nhận.
- Phân biệt luồng chính, nhánh thay thế và luồng ngoại lệ.
- Biểu diễn điều kiện rẽ nhánh, điểm hợp nhất, vòng lặp, xử lý song song và phục hồi.
- Chuyển các đường đi trong mô hình thành test case có tiền điều kiện, dữ liệu, thao tác và kết quả mong đợi.
- Đánh giá độ bao phủ hành vi và duy trì liên kết giữa mô hình, quy tắc và test case.

## 1. Mô hình luồng nghiệp vụ là gì?

Mô hình luồng nghiệp vụ là cách biểu diễn có cấu trúc các hoạt động và quyết định trong một quy trình. Mô hình cho thấy điểm bắt đầu, các bước xử lý, điều kiện chuyển tiếp, vai trò tham gia và những kết quả có thể xảy ra. Nó có thể được trình bày bằng lưu đồ, sơ đồ hoạt động UML, BPMN hoặc một bảng luồng có cấu trúc.

Mô hình trả lời các câu hỏi thực tế:

- Quy trình bắt đầu bởi sự kiện hoặc điều kiện nào?
- Ai chịu trách nhiệm cho từng hoạt động?
- Hoạt động nào phải hoàn tất trước hoạt động khác?
- Điều kiện nào quyết định đường đi tiếp theo?
- Có những lựa chọn hợp lệ nào ngoài luồng thông thường?
- Khi dữ liệu, quyền, dịch vụ hoặc thao tác không đáp ứng yêu cầu, quy trình xử lý ra sao?
- Mỗi đường đi kết thúc ở trạng thái hoặc kết quả nào?

Mô hình cần đủ rõ để người khác có thể lần theo một đường đi và xác định hành vi mong đợi. Nó không nhất thiết mô tả từng câu lệnh hoặc chi tiết giao diện. Chỉ đưa chi tiết kỹ thuật vào khi chi tiết đó làm thay đổi hành vi có thể kiểm thử, chẳng hạn thao tác gửi lại yêu cầu, thời gian chờ hoặc xử lý giao dịch trùng lặp.

### Phân biệt mô hình quy trình và mô hình trạng thái

Hai loại mô hình thường bổ trợ cho nhau:

| Mô hình | Tập trung mô tả | Ví dụ câu hỏi |
|---|---|---|
| Luồng nghiệp vụ hoặc luồng hoạt động | Trình tự hoạt động, quyết định, vai trò và đường đi của quy trình | Sau khi gửi đơn, bước nào xảy ra và điều kiện nào dẫn tới bước tiếp theo? |
| Mô hình trạng thái | Các trạng thái hợp lệ của một đối tượng và sự kiện làm đối tượng chuyển trạng thái | Đơn hàng đang ở trạng thái Đã xác nhận có được chuyển thẳng sang Đã hoàn tiền không? |

Một quy trình đặt hàng có thể được mô tả bằng luồng hoạt động, trong khi đối tượng đơn hàng có mô hình trạng thái riêng như Nháp, Chờ thanh toán, Đã xác nhận, Đã hủy và Đã hoàn tiền. Khi một bước trong luồng làm thay đổi trạng thái đơn, cần kiểm tra tính nhất quán giữa hai mô hình.

## 2. Các thành phần của mô hình hành vi

### Điểm bắt đầu và kết thúc

Điểm bắt đầu xác định sự kiện khởi tạo quy trình, chẳng hạn người dùng gửi đơn, nhân viên tiếp nhận hồ sơ hoặc một lịch chạy đến hạn. Điểm kết thúc thể hiện kết quả của một đường đi. Một quy trình có thể có nhiều kết thúc: hoàn tất thành công, bị từ chối, bị hủy hoặc chờ xử lý tiếp.

Tên điểm kết thúc nên thể hiện kết quả nghiệp vụ. “Kết thúc” chung chung không cho biết đơn đã được tạo, bị từ chối hay đang chờ. Khi cần, ghi trạng thái cuối và tác động dữ liệu đi kèm.

### Hoạt động

Hoạt động là công việc được thực hiện bởi người dùng, vai trò nghiệp vụ hoặc hệ thống. Dùng động từ và đối tượng cụ thể, ví dụ “Kiểm tra tồn kho”, “Phê duyệt yêu cầu” hoặc “Gửi thông báo thanh toán”. Nếu một ô chứa nhiều công việc có thể thất bại độc lập hoặc do các vai trò khác nhau thực hiện, hãy cân nhắc tách thành các hoạt động riêng.

### Nút quyết định và điều kiện bảo vệ

Nút quyết định tách luồng dựa trên một điều kiện. Mỗi nhánh ra cần có điều kiện bảo vệ (guard) rõ ràng, ví dụ [còn đủ hàng] và [không đủ hàng]. Điều kiện phải dựa trên dữ liệu hoặc sự kiện có thể xác định được.

Với quyết định loại trừ, các nhánh nên bao phủ mọi khả năng hợp lệ và không chồng lấn. Nếu điều kiện là “đủ điều kiện” và “không đủ điều kiện”, cần định nghĩa chính xác tiêu chí đủ điều kiện. Tránh để một giá trị rơi vào cả hai nhánh hoặc không rơi vào nhánh nào.

Nếu có nhiều điều kiện, xác định rõ thứ tự đánh giá hoặc biểu diễn tổ hợp điều kiện bằng bảng quyết định. Không dựa vào vị trí nhánh trên sơ đồ để ngầm hiểu nhánh nào được ưu tiên.

### Điểm hợp nhất

Điểm hợp nhất đưa các nhánh thay thế trở lại cùng một luồng khi chúng có thể tiếp tục bằng một bước chung. Chỉ hợp nhất khi các nhánh đã đáp ứng điều kiện cần thiết để thực hiện hoạt động tiếp theo. Ví dụ, khách hàng có thể chọn giao hàng tận nơi hoặc nhận tại cửa hàng; sau khi lựa chọn hợp lệ được ghi nhận, cả hai nhánh có thể tiếp tục tới bước xác nhận đơn.

Không hợp nhất các nhánh có trạng thái hoặc nghĩa vụ khác nhau nếu bước tiếp theo không xử lý được sự khác biệt đó. Nhánh bị từ chối không nên nhập lại luồng xử lý thành công như thể yêu cầu đã hợp lệ.

### Vòng lặp và thao tác lặp lại

Vòng lặp biểu diễn việc quay lại một bước trước đó, chẳng hạn sửa dữ liệu sau khi kiểm tra không đạt hoặc thử lại thanh toán. Mô hình phải chỉ ra:

- Điều kiện cho phép lặp.
- Bước được thực hiện lại.
- Điều kiện thoát vòng lặp.
- Giới hạn số lần hoặc thời hạn, nếu có.
- Trạng thái và tác động đã tạo ở những lần trước.

Nếu yêu cầu không quy định giới hạn thử lại, ghi nhận là điểm cần làm rõ. Không tự đặt số lần tối đa trong test case. Với thao tác có thể tạo tác động tài chính hoặc dữ liệu, cần xác định cơ chế chống xử lý trùng lặp trước khi cho phép gửi lại.

### Xử lý song song

Một số quy trình thực hiện nhiều công việc đồng thời, ví dụ kiểm tra hạn mức và kiểm tra danh sách cảnh báo. Mô hình cần chỉ ra hoạt động nào có thể chạy song song, điều kiện để tiếp tục sau khi các hoạt động hoàn tất và cách xử lý khi chỉ một nhánh thất bại.

Nếu quy trình yêu cầu tất cả nhánh phải thành công, mô hình cần thể hiện điểm đồng bộ. Nếu chỉ cần một nhánh thành công hoặc các nhánh độc lập, phải mô tả quy tắc tương ứng. Không suy luận hành vi đồng bộ chỉ từ cách các ô được vẽ cạnh nhau.

### Vai trò và làn trách nhiệm

Làn trách nhiệm (swimlane) nhóm hoạt động theo vai trò, bộ phận hoặc hệ thống chịu trách nhiệm. Nó giúp phát hiện bước chưa có chủ sở hữu, chuyển giao không rõ ràng hoặc quyền thực hiện chưa được quy định.

Ví dụ, khách hàng gửi yêu cầu, hệ thống kiểm tra dữ liệu, nhân viên phê duyệt và dịch vụ thanh toán xử lý giao dịch. Mỗi hoạt động cần có chủ thể thực hiện và quyền phù hợp. Một thao tác do hệ thống tự động thực hiện không nên được mô tả như hành động của nhân viên nếu trách nhiệm khác nhau.

## 3. Phân biệt luồng chính, nhánh thay thế và ngoại lệ

Ba loại đường đi đều quan trọng nhưng có ý nghĩa khác nhau.

| Loại đường đi | Ý nghĩa | Ví dụ |
|---|---|---|
| Luồng chính (happy path) | Chuỗi hoạt động phổ biến dẫn tới kết quả thành công khi các điều kiện thông thường đều thỏa mãn | Giỏ hàng hợp lệ, còn hàng, thanh toán thành công và đơn được xác nhận. |
| Nhánh thay thế (alternative flow) | Một lựa chọn hợp lệ khác vẫn đáp ứng mục tiêu nghiệp vụ | Khách hàng chọn nhận hàng tại cửa hàng thay vì giao tận nơi. |
| Luồng ngoại lệ (exception flow) | Xử lý khi điều kiện không đạt, thao tác thất bại hoặc sự cố làm gián đoạn quy trình | Không đủ hàng, thanh toán bị từ chối hoặc dịch vụ thanh toán không phản hồi. |

Không phải mọi nhánh khác luồng chính đều là lỗi. Chọn phương thức giao hàng khác là một nhánh thay thế hợp lệ. Ngược lại, thiếu quyền phê duyệt hoặc dữ liệu bắt buộc không hợp lệ thường dẫn tới nhánh ngoại lệ hoặc từ chối.

Một nhánh ngoại lệ tốt phải mô tả kết quả và cách xử lý sau sự cố. Chỉ vẽ mũi tên “lỗi” rồi dừng không đủ để kiểm thử. Cần biết hệ thống giữ hay giải phóng tài nguyên, có hoàn tác tác động trước đó không, trạng thái cuối là gì, người dùng nhận được thông tin nào và ai cần tiếp tục xử lý.

### Những nhóm ngoại lệ nên tìm kiếm

- **Dữ liệu:** thiếu trường bắt buộc, sai định dạng, vượt giới hạn, không tồn tại hoặc không còn hợp lệ.
- **Quyền và chính sách:** người dùng không có quyền, hồ sơ không đủ điều kiện hoặc vi phạm quy tắc nghiệp vụ.
- **Tài nguyên:** hết hàng, vượt hạn mức, khóa hoặc tài nguyên đã được sử dụng.
- **Tích hợp:** dịch vụ bên ngoài từ chối, không phản hồi, trả dữ liệu không hợp lệ hoặc kết nối bị gián đoạn.
- **Trạng thái và thời gian:** thao tác không hợp lệ với trạng thái hiện tại, yêu cầu đến sau hạn hoặc dữ liệu thay đổi trong lúc xử lý.
- **Tính toàn vẹn:** gửi lặp, xử lý đồng thời, ghi nhận một phần hoặc cập nhật không thành công sau khi một tác động khác đã hoàn tất.

Với từng ngoại lệ, hãy xác định liệu hệ thống từ chối ngay, yêu cầu người dùng sửa, cho phép thử lại, chuyển sang xử lý thủ công hay thực hiện bù trừ. Cách xử lý phải dựa trên yêu cầu đã được xác nhận.

## 4. Quy trình xây dựng mô hình từ yêu cầu

### Bước 1: Xác định phạm vi và mục tiêu quy trình

Ghi rõ sự kiện bắt đầu, kết quả mong muốn, đối tượng tham gia và ranh giới trách nhiệm. Xác định quy trình nào nằm trong phạm vi và hệ thống bên ngoài nào chỉ đóng vai trò phụ thuộc.

Ví dụ, nếu phạm vi là “tạo đơn hàng”, cần làm rõ quy trình kết thúc khi đơn được lưu, khi thanh toán thành công hay khi đơn được bàn giao cho đơn vị vận chuyển. Khác biệt này ảnh hưởng trực tiếp đến trạng thái cuối và test case.

### Bước 2: Trích xuất hoạt động và quy tắc

Từ yêu cầu, user story, tiêu chí chấp nhận và quy trình hiện có, lập danh sách hoạt động, vai trò, dữ liệu, sự kiện và quy tắc. Gắn mã định danh cho các quy tắc quan trọng. Mỗi hoạt động nên có đầu vào và kết quả quan sát được.

### Bước 3: Sắp xếp trình tự và điểm quyết định

Nối các hoạt động theo quan hệ trước/sau. Với mỗi điểm quyết định, ghi điều kiện của từng nhánh. Kiểm tra các điều kiện có đầy đủ, loại trừ lẫn nhau và có thể xác định từ dữ liệu sẵn có hay không.

Nếu một quyết định có quá nhiều tổ hợp, dùng bảng quyết định để phân tích trước rồi đưa các kết quả chính vào sơ đồ. Điều này giúp sơ đồ dễ đọc mà vẫn giữ được logic kiểm thử.

### Bước 4: Bổ sung nhánh thay thế và ngoại lệ

Đi qua từng hoạt động và hỏi: điều kiện nào khiến hoạt động không thể hoàn tất? Có lựa chọn hợp lệ nào khác? Có thể thử lại không? Nếu thất bại sau khi một tác động đã xảy ra, cần hoàn tác hay bù trừ thế nào?

Đặc biệt xem xét điểm tích hợp, điểm ghi dữ liệu, điểm thu tiền, điểm thay đổi trạng thái và bước phê duyệt. Đây thường là nơi có hậu quả lớn nếu luồng bị ngắt giữa chừng.

### Bước 5: Xác định điểm hợp nhất, vòng lặp và trạng thái cuối

Đảm bảo mỗi nhánh biết nơi tiếp tục hoặc nơi kết thúc. Với vòng lặp, mô tả điều kiện vào và thoát. Với xử lý song song, xác định điều kiện đồng bộ. Với mỗi kết thúc, ghi rõ trạng thái nghiệp vụ và tác động đã xảy ra.

### Bước 6: Kiểm tra mô hình với người liên quan

Đọc mô hình từ đầu tới cuối theo từng đường đi. Đối chiếu với chủ sở hữu nghiệp vụ, người vận hành và nhóm phát triển để xác nhận vai trò, điều kiện, thứ tự, ngoại lệ và kết quả. Đánh dấu những phần chưa có căn cứ là câu hỏi hoặc giả định cần xác nhận.

### Bước 7: Chuyển đường đi thành test case

Chọn các đường đi theo tiêu chí bao phủ và rủi ro. Mỗi test case cần chỉ ra đường đi hoặc quy tắc được kiểm chứng, tiền điều kiện, dữ liệu, thao tác, kết quả mong đợi và trạng thái cuối. Nếu một đường đi chưa thể kiểm thử vì yêu cầu còn mơ hồ, ghi rõ điểm chặn.

## 5. Ví dụ: mô hình quy trình đặt hàng trực tuyến

Giả sử một cửa hàng có quy trình minh họa sau:

- Khách hàng gửi giỏ hàng để tạo đơn.
- Hệ thống kiểm tra dữ liệu giỏ hàng và tồn kho.
- Nếu giỏ hàng hợp lệ và còn đủ hàng, hệ thống giữ hàng rồi yêu cầu thanh toán.
- Thanh toán thành công dẫn tới xác nhận đơn.
- Thanh toán bị từ chối dẫn tới giải phóng hàng đã giữ và cho phép khách hàng chọn cách xử lý tiếp theo.
- Nếu dịch vụ thanh toán không phản hồi, hệ thống phải kiểm tra trạng thái giao dịch trước khi gửi lại để tránh thu tiền hai lần.
- Nếu không đủ hàng, khách hàng có thể sửa giỏ hàng hoặc rời quy trình.

Đây là mô hình minh họa cho mục đích học tập. Các quy tắc về thời hạn giữ hàng, số lần thử thanh toán và thời gian chờ cần được xác nhận trong một dự án thực tế.

### Sơ đồ luồng

~~~mermaid
flowchart TD
    A([Bắt đầu]) --> B[Khách hàng gửi giỏ hàng]
    B --> C{Giỏ hàng hợp lệ?}
    C -- Không --> D[Hiển thị lỗi và yêu cầu sửa]
    D --> E{Sửa giỏ hàng?}
    E -- Có --> B
    E -- Không --> Z1([Kết thúc: khách rời quy trình])
    C -- Có --> F[Kiểm tra tồn kho]
    F --> G{Còn đủ hàng?}
    G -- Không --> H[Thông báo mặt hàng không đủ]
    H --> I{Sửa giỏ hàng?}
    I -- Có --> B
    I -- Không --> Z1
    G -- Có --> J[Giữ hàng]
    J --> K[Yêu cầu thanh toán]
    K --> L{Kết quả thanh toán?}
    L -- Thành công --> M[Tạo đơn đã xác nhận]
    M --> N[Gửi xác nhận cho khách hàng]
    N --> Z2([Kết thúc: đơn đã xác nhận])
    L -- Bị từ chối --> O[Giải phóng hàng đã giữ]
    O --> P{Khách muốn thử phương thức khác?}
    P -- Có --> Q[Chọn phương thức thanh toán]
    Q --> F
    P -- Không --> R[Đóng quy trình thanh toán thất bại]
    R --> Z3([Kết thúc: chưa có đơn xác nhận])
    L -- Không rõ hoặc hết thời gian chờ --> S[Tra cứu trạng thái giao dịch]
    S --> T{Đã ghi nhận thanh toán?}
    T -- Có --> M
    T -- Chưa thanh toán --> U{Có thể gửi lại an toàn?}
    U -- Có --> K
    U -- Không --> V[Chuyển xử lý đối soát]
    V --> Z4([Kết thúc: chờ đối soát])
~~~

Sơ đồ có một luồng chính đi từ giỏ hàng hợp lệ tới xác nhận đơn. Các lựa chọn sửa giỏ hàng và chọn phương thức thanh toán khác là nhánh thay thế. Giỏ hàng không hợp lệ, không đủ hàng và thanh toán bị từ chối là các nhánh xử lý ngoại lệ. Trường hợp không rõ kết quả thanh toán có đường đi riêng vì hệ thống chưa thể kết luận giao dịch thất bại.

Điểm quan trọng trong ví dụ là không gửi lại yêu cầu thanh toán ngay sau khi hết thời gian chờ. Dịch vụ có thể đã xử lý giao dịch nhưng phản hồi bị mất. Hệ thống cần tra cứu trạng thái hoặc đối soát trước khi quyết định gửi lại. Nếu không, cùng một thao tác có thể tạo ra hai lần thu tiền.

### Bảng mô tả các nhánh

| Nhánh | Điều kiện | Hành vi cần kiểm tra | Kết quả cuối hoặc bước tiếp |
|---|---|---|---|
| FL-01: Thành công | Giỏ hàng hợp lệ, đủ hàng, thanh toán thành công | Giữ hàng, ghi nhận thanh toán, tạo đơn và gửi xác nhận | Đơn đã xác nhận |
| FL-02: Sửa dữ liệu | Giỏ hàng không hợp lệ và khách chọn sửa | Hiển thị lỗi phù hợp, cho phép sửa và kiểm tra lại | Quay lại bước gửi giỏ hàng |
| FL-03: Hết hàng | Không đủ tồn kho | Thông báo mặt hàng thiếu và cho phép sửa hoặc rời quy trình | Quay lại hoặc kết thúc |
| FL-04: Thanh toán bị từ chối | Dịch vụ trả kết quả từ chối rõ ràng | Giải phóng hàng đã giữ, cho phép chọn phương thức khác hoặc dừng | Thử lại theo lựa chọn hoặc kết thúc |
| FL-05: Kết quả không rõ | Hết thời gian chờ hoặc không nhận được phản hồi | Tra cứu giao dịch trước khi quyết định thử lại | Xác nhận, thử lại an toàn hoặc đối soát |

### Từ nhánh thành test case

| Test ID | Đường đi | Dữ liệu và thao tác | Kết quả mong đợi |
|---|---|---|---|
| TC-FL-01 | FL-01 | Giỏ hàng hợp lệ, tồn kho đủ, thanh toán thành công | Một đơn được xác nhận; trạng thái và thông tin thanh toán nhất quán; khách nhận thông báo. |
| TC-FL-02 | FL-02 | Thiếu trường bắt buộc, khách sửa dữ liệu hợp lệ rồi gửi lại | Lỗi được chỉ rõ; dữ liệu sửa được chấp nhận; quy trình tiếp tục kiểm tra. |
| TC-FL-03 | FL-03 | Số lượng yêu cầu lớn hơn tồn kho | Hệ thống không xác nhận đơn; thông báo mặt hàng thiếu; không giữ quá số lượng tồn kho. |
| TC-FL-04 | FL-04 | Dịch vụ thanh toán trả kết quả từ chối | Hàng đã giữ được giải phóng theo quy tắc; không ghi nhận thanh toán thành công; khách có lựa chọn tiếp theo. |
| TC-FL-05 | FL-05 | Yêu cầu thanh toán hết thời gian chờ nhưng giao dịch đã được ghi nhận ở dịch vụ | Hệ thống tra cứu được giao dịch và xác nhận đơn đúng một lần; không gửi giao dịch thu tiền trùng. |
| TC-FL-06 | FL-05 | Hết thời gian chờ và tra cứu xác nhận chưa có thanh toán | Chỉ gửi lại khi điều kiện an toàn được thỏa mãn; nếu chưa rõ, chuyển đối soát và giữ trạng thái phù hợp. |
| TC-FL-07 | FL-04 | Thanh toán bị từ chối, khách chọn phương thức khác | Hệ thống kiểm tra lại tồn kho và giữ hàng thành công trước khi gửi yêu cầu thanh toán mới. |

Các test case trên chỉ có thể được thực thi nhất quán khi dự án xác định được cách tra cứu giao dịch, tiêu chí “gửi lại an toàn”, chính sách giữ hàng và trạng thái đơn trong lúc đối soát. Nếu các chi tiết đó chưa có trong yêu cầu, cần ghi câu hỏi làm rõ thay vì tự tạo kết quả mong đợi.

## 6. Từ mô hình tới tiêu chí bao phủ kiểm thử

Không có một mức bao phủ duy nhất phù hợp cho mọi mô hình. Chọn tiêu chí dựa trên độ phức tạp của luồng, hậu quả khi sai và nguồn lực kiểm thử.

### Bao phủ nút hoạt động

Mỗi hoạt động trong phạm vi được thực hiện ít nhất một lần. Tiêu chí này giúp phát hiện hoạt động chưa được kiểm tra, nhưng chưa đảm bảo các nhánh quyết định đều được đi qua.

### Bao phủ nhánh hoặc cạnh

Mỗi cạnh chuyển tiếp trong mô hình được đi qua ít nhất một lần. Với một quyết định có hai kết quả, cần có test case cho cả hai kết quả. Bao phủ nhánh thường phát hiện lỗi điều kiện tốt hơn bao phủ hoạt động.

### Bao phủ kết quả quyết định

Mỗi kết quả của từng điều kiện quyết định được kiểm tra. Với quyết định phức hợp như A và B, cần cân nhắc kiểm tra từng điều kiện có thể làm thay đổi kết quả, không chỉ kiểm tra một tổ hợp đúng và một tổ hợp sai. Kỹ thuật bảng quyết định hoặc tiêu chí điều kiện độc lập có thể hỗ trợ.

### Bao phủ đường đi

Một đường đi là chuỗi hoạt động và nhánh từ điểm bắt đầu tới một điểm kết thúc. Bao phủ mọi đường đi chỉ khả thi với mô hình nhỏ, không có vòng lặp hoặc số tổ hợp hữu hạn. Khi có vòng lặp, cần giới hạn số lần lặp theo yêu cầu hoặc chọn các trường hợp đại diện như không lặp, lặp một lần và đạt giới hạn đã quy định.

### Bao phủ ngoại lệ và phục hồi

Kiểm tra mỗi loại ngoại lệ quan trọng, kết quả cuối và tác động bù trừ. Đừng chỉ kiểm tra thông báo lỗi. Ví dụ, khi thanh toán bị từ chối, cần xác minh hàng đã giữ được giải phóng, trạng thái đơn không bị xác nhận và không có khoản thu thành công ngoài dự kiến.

### Ưu tiên theo rủi ro

Khi mô hình có nhiều đường đi, ưu tiên các đường đi có khả năng xảy ra và hậu quả cao nếu lỗi: thu tiền, phân quyền, dữ liệu nhạy cảm, thay đổi trạng thái không thể đảo ngược, xử lý đồng thời hoặc tích hợp bên ngoài. Ghi rõ lý do nếu một nhánh ít rủi ro được kiểm thử ở mức thấp hơn.

| Tiêu chí | Câu hỏi đánh giá | Giới hạn cần nhớ |
|---|---|---|
| Bao phủ nút | Mọi hoạt động có được thực hiện? | Có thể bỏ sót kết quả của quyết định. |
| Bao phủ nhánh | Mọi kết quả chuyển tiếp có được đi qua? | Chưa chắc đã bao phủ mọi tổ hợp điều kiện. |
| Bao phủ điều kiện | Mỗi điều kiện có thể làm thay đổi quyết định đã được kiểm tra? | Cần định nghĩa điều kiện và quan hệ logic rõ ràng. |
| Bao phủ đường đi | Các chuỗi hoạt động quan trọng có được kiểm tra? | Số đường đi tăng nhanh khi có nhiều nhánh và vòng lặp. |
| Bao phủ ngoại lệ | Thất bại, phục hồi và trạng thái cuối có được kiểm tra? | Cần xác định tác động phụ và cách bù trừ. |

## 7. Kiểm tra chất lượng mô hình

Một mô hình hữu ích cần đúng với yêu cầu, đủ rõ để kiểm thử và có thể được duy trì khi nghiệp vụ thay đổi. Trước khi dùng mô hình để tạo test case, kiểm tra các điểm sau:

- **Phạm vi:** điểm bắt đầu, kết thúc và ranh giới hệ thống đã rõ.
- **Vai trò:** mỗi hoạt động có chủ thể hoặc hệ thống chịu trách nhiệm.
- **Trình tự:** quan hệ trước/sau và điểm đồng bộ không mâu thuẫn.
- **Quyết định:** mọi nhánh có điều kiện rõ ràng, có thể kiểm tra và không bỏ sót kết quả hợp lệ.
- **Nhánh hợp nhất:** các nhánh chỉ nhập lại khi điều kiện tiếp tục đã được đáp ứng.
- **Vòng lặp:** có điều kiện lặp, điều kiện thoát và giới hạn nếu yêu cầu quy định.
- **Ngoại lệ:** lỗi dữ liệu, quyền, tài nguyên, tích hợp và trạng thái đã được xem xét.
- **Phục hồi:** có quy định về thử lại, hoàn tác, bù trừ hoặc xử lý thủ công khi cần.
- **Kết thúc:** mỗi đường đi có kết quả hoặc trạng thái cuối dễ hiểu.
- **Truy vết:** hoạt động và nhánh quan trọng liên kết được với yêu cầu, quy tắc và test case.

### Dấu hiệu của mô hình chưa tốt

| Dấu hiệu | Hệ quả | Cách cải thiện |
|---|---|---|
| Nhánh chỉ ghi “Có/Không” nhưng không nêu điều kiện | Người đọc không biết dữ liệu nào quyết định nhánh | Ghi điều kiện cụ thể trên từng nhánh. |
| Có đường đi không tới kết thúc hoặc không có bước tiếp | Không xác định được kết quả của kịch bản | Bổ sung điểm tiếp tục, kết thúc hoặc ghi rõ trạng thái chờ. |
| Nhánh ngoại lệ chỉ hiển thị thông báo | Bỏ sót tác động dữ liệu và tài nguyên | Mô tả trạng thái, hoàn tác, thử lại và thông báo. |
| Vòng lặp không có điều kiện thoát | Có nguy cơ lặp vô hạn hoặc kiểm thử không xác định | Xác định điều kiện thoát và giới hạn theo yêu cầu. |
| Một hoạt động chứa nhiều trách nhiệm | Khó xác định lỗi thuộc bước nào và ai chịu trách nhiệm | Tách hoạt động theo trách nhiệm hoặc kết quả kiểm chứng. |
| Sơ đồ chứa quá nhiều chi tiết giao diện | Khó nhìn thấy logic nghiệp vụ | Giữ mức trừu tượng phù hợp và đưa chi tiết phụ vào ghi chú. |
| Không ghi nguồn của quy tắc | Khó xác nhận hoặc cập nhật mô hình | Gắn mã yêu cầu, phiên bản và chủ sở hữu. |

## 8. Duy trì mô hình và khả năng truy vết

Mô hình là một phần của tài liệu yêu cầu và thiết kế kiểm thử, vì vậy cần được cập nhật khi chính sách, vai trò, tích hợp hoặc trạng thái nghiệp vụ thay đổi. Một thay đổi ở nhánh có thể ảnh hưởng đến nhiều đường đi, test case, dữ liệu kiểm thử và kết quả mong đợi.

Nên duy trì liên kết hai chiều:

| Thành phần | Liên kết cần có |
|---|---|
| Yêu cầu hoặc quy tắc | Mã hoạt động, quyết định hoặc nhánh trong mô hình |
| Hoạt động hoặc nhánh | Yêu cầu nguồn và test case kiểm tra đường đi |
| Test case | Đường đi, điều kiện và kết quả cuối được kiểm chứng |
| Lỗi phát hiện | Test case, nhánh và quy tắc bị ảnh hưởng |

Khi cập nhật mô hình:

1. Ghi nhận yêu cầu và phiên bản thay đổi.
2. Xác định hoạt động, quyết định, nhánh và kết thúc chịu ảnh hưởng.
3. Tìm các test case liên kết trực tiếp và các đường đi phụ thuộc.
4. Đánh giá lại dữ liệu, tiền điều kiện, kết quả mong đợi và mức ưu tiên.
5. Cập nhật trạng thái kiểm thử và lưu dấu vết quyết định.

Không nên xóa nhánh hoặc test case cũ mà không giữ lịch sử theo quy trình quản lý của dự án. Dấu vết lịch sử giúp giải thích vì sao một hành vi đã thay đổi và hỗ trợ điều tra lỗi ở phiên bản trước.

## 9. Checklist trước khi thiết kế test case

- [ ] Điểm bắt đầu, phạm vi và kết quả kết thúc đã được xác định.
- [ ] Các hoạt động có tên rõ ràng và có chủ thể chịu trách nhiệm.
- [ ] Mọi nút quyết định có điều kiện bảo vệ cụ thể.
- [ ] Các nhánh thay thế hợp lệ đã được phân biệt với nhánh ngoại lệ.
- [ ] Các nhánh quan trọng đều có đường đi tiếp hoặc kết quả kết thúc.
- [ ] Vòng lặp có điều kiện vào, điều kiện thoát và giới hạn khi được quy định.
- [ ] Tích hợp, xử lý đồng thời, timeout và gửi lại đã được xem xét.
- [ ] Ngoại lệ có cách phục hồi, bù trừ hoặc chuyển xử lý rõ ràng.
- [ ] Trạng thái và tác động dữ liệu cuối của từng đường đi đã rõ.
- [ ] Đã chọn tiêu chí bao phủ phù hợp với rủi ro.
- [ ] Mỗi test case có thể truy ngược tới nhánh và yêu cầu liên quan.
- [ ] Các điểm mơ hồ được ghi nhận để xác nhận trước khi chốt kết quả mong đợi.

## Kết luận

Mô hình luồng nghiệp vụ làm rõ cách một quy trình vận hành qua các hoạt động, quyết định và kết quả. Khi mô hình bao gồm luồng chính, nhánh thay thế, ngoại lệ và cách phục hồi, nhóm kiểm thử có thể chọn đường đi có căn cứ, kiểm tra trạng thái cuối và đánh giá độ bao phủ theo rủi ro. Liên kết mô hình với yêu cầu và test case giúp kiểm soát tác động khi quy trình thay đổi.
