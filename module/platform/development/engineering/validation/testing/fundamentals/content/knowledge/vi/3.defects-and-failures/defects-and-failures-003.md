# Khiếm khuyết trong yêu cầu, thiết kế, mã nguồn và cấu hình

Một người dùng đặt hai vé nhưng được xác nhận ba vé. Một đơn đặt chỗ đã hết hạn vẫn giữ chỗ. Một API trả thông tin của khách hàng khác. Những biểu hiện ấy thường khiến ta nghĩ ngay đến “bug trong code”. Tuy nhiên, hành vi sai có thể bắt nguồn từ **yêu cầu viết thiếu**, **thiết kế xử lý trạng thái chưa đúng**, **mã nguồn thực thi sai quy tắc** hoặc **cấu hình môi trường khác với điều được kỳ vọng**. Thậm chí, cùng một biểu hiện có thể do nhiều nguyên nhân kết hợp.

Trong chương **Sai sót và khiếm khuyết** của module **VALIDATION_TESTING_FUNDAMENTALS**, bài này tập trung trả lời ba câu hỏi: *khiếm khuyết nằm ở loại sản phẩm công việc nào; nó có thể tạo ra failure như thế nào; và người kiểm thử phát hiện, mô tả, hỗ trợ ngăn ngừa ra sao?* Hiểu được các tầng xuất hiện khiếm khuyết giúp người học vận dụng những khái niệm error, defect, failure; verification và validation; thiết kế test case, chuẩn bị môi trường, chọn mức kiểm thử và ghi nhận lỗi dựa trên mức rủi ro.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **error** của con người, **defect** trong sản phẩm công việc và **failure** quan sát khi thực thi.
2. Nhận diện các kiểu khiếm khuyết thường gặp trong **yêu cầu**, **thiết kế**, **mã nguồn** và **cấu hình**, kể cả khi chưa chạy phần mềm.
3. Giải thích vì sao **nơi failure xuất hiện**, **nơi defect tồn tại** và **nguồn gốc defect được đưa vào** có thể khác nhau.
4. Chọn hoạt động review, phân tích tĩnh, test case và kiểm thử ở các cấp độ phù hợp với từng tầng.
5. Thiết kế phép thử có **điều kiện – thao tác – kết quả kỳ vọng – quan sát thực tế**, đồng thời phân biệt vấn đề thiếu oracle với một failure đã xác minh.
6. Viết bug report có thể tái hiện, tham gia phân tích nguyên nhân và kiểm chứng bản sửa mà không quy kết thiếu bằng chứng.

## 1. Khiếm khuyết không chỉ là dòng code sai

Trong kiểm thử phần mềm, **defect** (cũng thường gọi là *fault* hoặc *bug* tùy ngữ cảnh) là thiếu sót, sai lệch hoặc không nhất quán trong một **sản phẩm công việc** (*work product*) có thể khiến sản phẩm không đáp ứng yêu cầu hoặc mục đích sử dụng. Sản phẩm công việc bao gồm tài liệu yêu cầu, mô hình thiết kế, mã nguồn, dữ liệu và cấu hình, không giới hạn ở file lập trình.

Ba khái niệm nền tảng cần tách bạch:

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Error – sai sót của con người** | Hành động, quyết định hoặc nhận định sai trong quá trình làm phần mềm | Người phân tích hiểu nhầm “tối đa bốn vé” thành “ít hơn bốn vé” |
| **Defect – khiếm khuyết** | Điều sai hoặc thiếu được đưa vào một tài liệu, thiết kế, mã, cấu hình... | Tài liệu hoặc điều kiện lập trình từ chối cả yêu cầu đặt đúng bốn vé |
| **Failure – biểu hiện sai khi chạy** | Hệ thống được thực thi nhưng cho hành vi khác với hành vi đúng đã xác định | Người dùng đặt bốn vé hợp lệ nhưng nhận thông báo từ chối |

Một sơ đồ nhân quả đơn giản:

~~~mermaid
flowchart LR
    A["Sai sót của con người (error)"] --> B["Khiếm khuyết trong sản phẩm công việc (defect)"]
    B --> C["Điều kiện kích hoạt trong thực thi"]
    C --> D["Failure quan sát được"]
    D --> E["Hậu quả với người dùng / hoạt động"]
~~~

Sơ đồ giúp hiểu chuỗi có thể xảy ra, **không có nghĩa mọi error chắc chắn tạo defect hay mọi defect đều luôn tạo failure**. Một điều kiện biên sai trong code có thể tồn tại nhiều tháng mà chưa ai đưa đúng dữ liệu để kích hoạt. Một phép thử cũng có thể thất bại vì dữ liệu setup sai hoặc script kiểm thử lỗi; do đó quan sát **test FAIL** chưa đủ chứng minh defect nằm ở sản phẩm.

**Ví dụ dễ phân biệt:** yêu cầu đã chốt “mỗi lần đặt tối đa bốn vé”, mã nguồn dùng điều kiện `quantity >= 4` để chặn. Người lập trình chọn nhầm toán tử (error), biểu thức `>= 4` là defect, còn khi khách đặt đúng bốn vé và bị chặn là failure. Một yêu cầu đặt năm vé bị từ chối lại là hành vi đúng; thử sai điều kiện sẽ không kích hoạt defect này.

### 1.1. Khiếm khuyết nằm ở đâu, được đưa vào khi nào và bộc lộ ở đâu?

Hãy phân biệt ba vị trí/thời điểm thường bị đánh đồng:

- **Nguồn gốc được đưa vào** (*injection/origin*): bước nào khiến quyết định hoặc mô tả sai lần đầu trở thành sản phẩm công việc? Ví dụ việc hiểu nhầm giới hạn vé xuất hiện khi phân tích yêu cầu.
- **Vị trí tồn tại** (*location*): hiện giờ chỗ nào đang chứa điều sai? Có thể ở tài liệu, quy tắc thiết kế, điều kiện mã nguồn, cấu hình hoặc nhiều nơi.
- **Nơi biểu hiện** (*manifestation*): người dùng hoặc phép thử nhìn thấy hành vi sai ở đâu? Ví dụ UI hiển thị “không thể đặt”, API trả từ chối hoặc database giữ sai số ghế.

Defect từ tài liệu có thể **lan truyền** sang sơ đồ, code và test oracle. Khi ấy chỉ sửa điều kiện mã nguồn mà không sửa tiêu chí chấp nhận, tài liệu và các bài test phụ thuộc sẽ tạo bất nhất mới. Ngược lại, failure trên UI có thể bắt nguồn từ cấu hình dịch vụ ở backend; UI chỉ là nơi biểu hiện.

### 1.2. Không phải mọi khác biệt đều là defect

Trước khi khẳng định có khiếm khuyết, kiểm tra:

1. **Hành vi kỳ vọng đã có nguồn tin cậy chưa?** Ví dụ tiêu chí chấp nhận, đặc tả đã duyệt, hợp đồng API, quy tắc nghiệp vụ.
2. **Nguồn kỳ vọng còn đúng phiên bản không?** Các quy tắc có thể thay đổi có chủ đích giữa release.
3. **Sự khác biệt có thuộc phạm vi cam kết không?** Một tính năng chưa được yêu cầu có thể là đề xuất cải tiến, không mặc nhiên là bug.
4. **Điều kiện kiểm thử có hợp lệ không?** Tài khoản, dữ liệu, thời gian và môi trường sai có thể làm kết quả không thể kết luận.

Yêu cầu thiếu rõ ràng là **vấn đề chất lượng yêu cầu cần xử lý**. Nếu chưa có quy tắc nào quy định cách làm tròn số tiền, không được tự suy ra phép tính phải làm tròn lên rồi gắn nhãn defect cho việc làm tròn xuống. Có thể ghi **câu hỏi/yêu cầu cần làm rõ** hoặc kết quả kiểm thử chưa thể kết luận, sau đó cập nhật oracle.

## 2. Bức tranh bốn tầng nơi khiếm khuyết có thể xuất hiện

| Tầng | Sản phẩm công việc chính | Các khiếm khuyết thường gặp | Cách phát hiện tiêu biểu |
| --- | --- | --- | --- |
| **Yêu cầu (requirements)** | User story, quy tắc nghiệp vụ, tiêu chí chấp nhận, hợp đồng chất lượng | Thiếu điều kiện, mơ hồ, mâu thuẫn, sai mục tiêu, không kiểm chứng được | Review yêu cầu, ví dụ phản chứng, bảng quyết định, xác nhận với stakeholder |
| **Thiết kế (design)** | Kiến trúc, mô hình dữ liệu, trạng thái, luồng giao tiếp, thiết kế bảo mật | Race condition, xử lý lỗi không đầy đủ, ranh giới quyền sai, mô hình dữ liệu không đáp ứng bất biến | Review thiết kế, sơ đồ trạng thái/sequence, threat modeling, phân tích kịch bản lỗi |
| **Mã nguồn (code)** | Hàm, lớp, endpoint, truy vấn, xử lý sự kiện | Sai toán tử, off-by-one, lỗi điều kiện, bỏ qua exception, tính toán sai, kiểm tra quyền thiếu | Code review, static analysis, unit/integration test, test biên, test bất biến |
| **Cấu hình (configuration)** | Biến môi trường, feature flag, deployment manifest, quyền dịch vụ, timeout, vùng giờ | Sai giá trị, sai đơn vị, nhầm môi trường, thiếu biến bắt buộc, thay đổi cấu hình không đồng nhất | Review cấu hình, kiểm tra schema, so sánh môi trường, smoke test sau triển khai |

Bốn nhóm trên là **góc nhìn phân tích**; ranh giới không luôn tách tuyệt đối. Một chính sách phân quyền sai có thể được thiết kế ở tầng kiến trúc rồi cụ thể hóa thành code và cấu hình IAM. Điều quan trọng là truy nguyên **quy tắc nào sai, vì sao và phải sửa những hiện vật nào**.

## 3. Khiếm khuyết trong yêu cầu: sai từ định nghĩa “đúng”

Yêu cầu quyết định sản phẩm phải làm gì, trong những điều kiện nào và kết quả nào là chấp nhận được. Nếu yêu cầu thiếu hoặc sai, đội triển khai có thể thực hiện **đúng theo tài liệu** nhưng sản phẩm vẫn không đáp ứng nhu cầu thực tế. Kiểm thử khi đó có nguy cơ đạt kết quả PASS giả nếu dùng chính tài liệu lỗi làm oracle mà không thực hiện validation.

### 3.1. Các kiểu khiếm khuyết thường gặp

| Kiểu | Ví dụ câu yêu cầu có vấn đề | Hậu quả có thể xảy ra | Cần làm rõ |
| --- | --- | --- | --- |
| **Mơ hồ (ambiguity)** | “Thông báo cho khách ngay sau khi đặt vé” | Các bên hiểu “ngay” là 1 giây, 1 phút hoặc khi hàng đợi rảnh | Thời điểm đo, ngưỡng phản hồi, kênh thông báo, điều kiện ngoại lệ |
| **Thiếu (omission)** | “Giữ chỗ trong 10 phút” nhưng không nói khi hết hạn thì gì xảy ra | Hệ thống có thể giữ ghế vĩnh viễn hoặc trả chỗ nhầm | Trạng thái sau hết hạn, giải phóng ghế, giao dịch đang thanh toán |
| **Mâu thuẫn (inconsistency)** | Một tài liệu nói tối đa 4 vé, tài liệu khác nói tối đa 5 | Code và test dùng chuẩn khác nhau | Quy tắc ưu tiên, phiên bản được chấp thuận |
| **Sai quy tắc nghiệp vụ** | Yêu cầu không cho khách hủy vé dù chính sách bán hàng cho phép | Sản phẩm đáp ứng tài liệu nhưng gây sai nghiệp vụ | Xác nhận với người chịu trách nhiệm nghiệp vụ |
| **Không kiểm thử được** | “Trang phải rất nhanh và ổn định” | Không thể xác định PASS/FAIL nhất quán | Ngưỡng, tải, thời gian, môi trường và cách đo |
| **Bỏ sót trường hợp âm/biên** | Nêu luồng thành công mà không có điều kiện tài khoản hết hạn | Người dùng nhận kết quả khó đoán khi đầu vào ngoài dự kiến | Mã lỗi, hành vi an toàn, quyền và giới hạn đầu vào |
| **Không xác định chất lượng phi chức năng** | Chỉ đặc tả chức năng xem vé mà không nêu quyền truy cập | API có thể lộ vé hoặc dữ liệu người khác | Đối tượng được phép, dữ liệu cần bảo vệ và điều kiện từ chối |

Một câu có nhiều cách hiểu **chưa chắc** chứng minh sản phẩm đang sai; nó chỉ ra rằng **oracle chưa chắc chắn**. Cần xác nhận bằng tài liệu cập nhật, người có thẩm quyền hoặc điều kiện chấp nhận chính thức trước khi đưa kết luận.

### 3.2. Kiểm tra yêu cầu bằng các câu hỏi cụ thể

Hãy thử bẻ một yêu cầu bằng những câu hỏi:

- Ai được thực hiện hành động? Ai không được phép?
- Đầu vào nhỏ nhất, lớn nhất, thiếu, trùng hoặc sai định dạng thì sao?
- Nếu hành động lặp lại, đồng thời hoặc đến sai thứ tự thì điều gì phải bất biến?
- Nếu dịch vụ phụ thuộc chậm, timeout hoặc không có mạng, hệ thống xử lý gì?
- Thời gian, múi giờ, đơn vị tính và quy tắc làm tròn được xác định chưa?
- Có tiêu chí chấp nhận **quan sát được** và ví dụ đúng/sai không?
- Quy tắc có phù hợp nhu cầu người dùng và các ràng buộc nghiệp vụ thực không?

Ví dụ cải thiện yêu cầu:

**Trước:** “Giữ vé tạm thời trong ít phút.”

**Sau, nếu nghiệp vụ đã phê duyệt:** “Sau khi tạo giữ chỗ thành công, hệ thống giữ số vé tương ứng **10 phút tính từ thời điểm máy chủ xác nhận**. Nếu chưa thanh toán thành công trước thời điểm hết hạn, giữ chỗ chuyển sang `EXPIRED` và ghế được trả về tồn khả dụng. Khách không thể xác nhận thanh toán cho giữ chỗ đã hết hạn.”

Phiên bản sau cho phép thiết kế **test case tại 9 phút 59 giây, đúng 10 phút và sau 10 phút**, đồng thời phải quy định rõ cách xử lý giao dịch thanh toán đang xử lý nếu tính năng có tình huống ấy.

### 3.3. Hoạt động phát hiện phù hợp

**Review yêu cầu/acceptance criteria** có thể phát hiện thiếu sót trước khi chạy bất kỳ phần mềm nào. Các công cụ tư duy hữu ích gồm phân hoạch tương đương, giá trị biên, bảng quyết định, sơ đồ trạng thái và ví dụ Given–When–Then. Với yêu cầu nhạy cảm về tiền, quyền hoặc dữ liệu, cần đại diện product, QA, phát triển, vận hành và chuyên gia phù hợp cùng kiểm tra.

Ví dụ tiêu chí chấp nhận:

~~~gherkin
Scenario: Chấp nhận số vé tối đa trong một yêu cầu
  Given sự kiện còn ít nhất 4 ghế khả dụng
  And tài khoản được phép đặt vé
  When khách yêu cầu giữ 4 vé
  Then hệ thống chấp nhận yêu cầu nếu các điều kiện khác đều hợp lệ
  And số ghế khả dụng giảm chính xác 4
~~~

Ví dụ là **đặc tả hành vi minh họa**. Điều kiện quyền, số ghế và thời gian giữ chỗ phải được thống nhất trong ngữ cảnh sản phẩm; chưa thể tự mặc định cho mọi hệ thống bán vé.

## 4. Khiếm khuyết trong thiết kế: quy tắc đúng nhưng cách tổ chức hệ thống sai

Yêu cầu có thể rõ ràng nhưng thiết kế chưa đảm bảo quy tắc đúng trong điều kiện thực tế. Đặc biệt, những lỗi **trạng thái, đồng thời, tích hợp, bảo mật và khôi phục** thường khó phát hiện nếu chỉ xét các bước thành công tuần tự.

### 4.1. Ví dụ race condition ở ghế còn lại

Giả sử một sự kiện có **20 ghế** và đã có **19 ghế được giữ hoặc xác nhận hợp lệ**. Hai khách A và B cùng yêu cầu giữ một ghế cuối.

Một thiết kế dễ lỗi:

~~~text
Yêu cầu A: đọc số ghế đã dùng = 19
Yêu cầu B: đọc số ghế đã dùng = 19
Yêu cầu A: thấy còn 1 chỗ, tạo giữ chỗ thành công
Yêu cầu B: thấy còn 1 chỗ, tạo giữ chỗ thành công
Kết quả: 21 ghế bị giữ/xác nhận, vượt giới hạn 20
~~~

Đây là vấn đề **kiểm tra rồi cập nhật không nguyên tử** (*check-then-act race*). Có thể phát sinh dù từng dòng code riêng lẻ nhìn có vẻ hợp lý trong trường hợp một người dùng. Thiết kế cần cơ chế duy trì bất biến “tổng số vé giữ chỗ còn hiệu lực cộng vé đã xác nhận không vượt quá 20”, chẳng hạn giao dịch có kiểm soát cạnh tranh, cập nhật có điều kiện nguyên tử hoặc cơ chế đặt chỗ phù hợp với kiến trúc. Việc chọn cụ thể cơ chế nào tùy database, hệ thống phân tán và yêu cầu về tính nhất quán.

~~~mermaid
sequenceDiagram
    participant A as Khách A
    participant S as Dịch vụ đặt vé
    participant B as Khách B
    A->>S: Giữ 1 ghế cuối
    B->>S: Giữ 1 ghế cuối
    Note over S: Hai yêu cầu đều đọc trạng thái còn 1 ghế
    S-->>A: Chấp nhận
    S-->>B: Chấp nhận
    Note over S: Vi phạm bất biến số ghế tối đa
~~~

**Dấu hiệu kiểm thử:** một test chạy tuần tự 100 lần chưa chắc tìm ra lỗi cạnh tranh. Cần điều kiện đồng thời được kiểm soát, nhiều lần thực thi có ghi ID, quan sát trạng thái cuối và kiểm tra bất biến; kiểm thử không hoàn toàn tái hiện được mọi lịch xen kẽ nên vẫn cần review thiết kế và bằng chứng về cơ chế bảo vệ.

### 4.2. Những nhóm khiếm khuyết thiết kế khác

| Nhóm | Ví dụ | Hướng phân tích và kiểm chứng |
| --- | --- | --- |
| **Trạng thái chưa đầy đủ** | Giữ chỗ `PENDING` không có đường chuyển sang `EXPIRED` khi timeout | Vẽ sơ đồ trạng thái, xác định transition, sự kiện và bất biến |
| **Xử lý lặp/retry sai** | Mạng chập chờn khiến hai yêu cầu thanh toán hợp lệ tạo hai giao dịch | Thiết kế idempotency theo hợp đồng và kiểm thử lặp/đồng thời |
| **Ranh giới tin cậy sai** | Backend chỉ dựa vào việc UI giấu nút để hạn chế đọc vé | Review quyền trên API và thử yêu cầu bằng tài khoản khác |
| **Phục hồi không nhất quán** | Ghi giữ chỗ thành công nhưng gửi thông báo lỗi làm toàn luồng bị xem như chưa hoàn thành | Review giao dịch, retry, trạng thái cuối và chiến lược bù trừ |
| **Khả năng mở rộng không đủ** | Thiết kế gọi đồng bộ một dịch vụ chậm ở mọi bước checkout | Đánh giá phụ thuộc, timeout, queue và ngưỡng tải |
| **Mô hình dữ liệu chưa đảm bảo quy tắc** | Không có cách xác định duy nhất vé/đơn hoặc kiểm soát quan hệ sở hữu | Review schema, ràng buộc và trường hợp cập nhật cạnh tranh |

Một thiết kế sai có thể được triển khai đúng theo tài liệu thiết kế và vẫn sinh failure. Vì vậy, câu hỏi verification **“code có đúng thiết kế?”** chưa đủ; cần hỏi thêm **“thiết kế có đáp ứng yêu cầu và các rủi ro thực tế không?”**.

### 4.3. Cách phát hiện từ sớm

Thực hiện review sơ đồ trạng thái, sơ đồ tương tác/sequence, phân tích dữ liệu bất biến, checklist xử lý lỗi và đánh giá quyền truy cập. Với rủi ro đáng kể, tổ chức thảo luận “điều gì xảy ra nếu...” cho mất kết nối, retry, thao tác song song, hết hạn, thay đổi quyền và khôi phục sau sự cố.

Không nhất thiết chờ API chạy được mới phát hiện rằng thiết kế thiếu trạng thái `EXPIRED`. Một sơ đồ trạng thái chính xác và những câu hỏi phản chứng có thể chỉ ra vấn đề ngay khi còn là tài liệu.

## 5. Khiếm khuyết trong mã nguồn: sai lệch của phần hiện thực

Ở tầng code, quy tắc có thể đã đúng trong yêu cầu và thiết kế nhưng bị triển khai sai. Lỗi thường nằm ở điều kiện, phép tính, thao tác dữ liệu, kiểm soát quyền, xử lý ngoại lệ hoặc tương tác với thư viện.

### 5.1. Sai điều kiện biên

Giả sử quy tắc đã xác nhận: mỗi lần đặt **từ 1 đến 4 vé**, bao gồm cả 1 và 4.

Mã giả có defect:

~~~python
def is_valid_quantity(quantity: int) -> bool:
    return 1 <= quantity < 4  # Sai: loại bỏ trường hợp quantity == 4
~~~

Hành vi đúng với quy tắc nêu trên:

~~~python
def is_valid_quantity(quantity: int) -> bool:
    return 1 <= quantity <= 4
~~~

Các test case hiệu quả tập trung tại biên:

| Dữ liệu | Kỳ vọng theo yêu cầu | Điều đang kiểm chứng |
| ---: | --- | --- |
| `0` | Từ chối | Nhỏ hơn mức tối thiểu |
| `1` | Chấp nhận | Đúng tại biên dưới |
| `3` | Chấp nhận | Đại diện phía trong |
| `4` | Chấp nhận | Đúng tại biên trên, có thể kích hoạt defect |
| `5` | Từ chối | Vượt biên trên |

Những phép thử này dựa vào tiền điều kiện **còn đủ ghế, tài khoản đủ quyền và các yếu tố khác hợp lệ**. Nếu sự kiện chỉ còn hai ghế thì đặt bốn vé bị từ chối có thể là đúng, không chứng minh lỗi điều kiện `< 4`. Khi cô lập một defect, phải kiểm soát các điều kiện có thể tạo cùng biểu hiện.

### 5.2. Các nhóm khiếm khuyết code đáng chú ý

| Nhóm | Ví dụ | Cách thử hoặc phân tích |
| --- | --- | --- |
| **Off-by-one** | Duyệt sai phạm vi, dùng `<` thay `<=` | Biên min/max, test tham số hóa |
| **Sai logic điều kiện** | Dùng `OR` thay `AND`, bỏ một điều kiện phân quyền | Bảng quyết định, nhánh đúng/sai và tổ hợp trọng yếu |
| **Sai kiểu và độ chính xác** | Dùng số thực nhị phân cho phép tính tiền cần độ chính xác thập phân | Kiểm tra số tiền, làm tròn theo đặc tả, giá trị lớn/nhỏ |
| **Thiếu kiểm tra đầu vào** | Chấp nhận `null`, số âm, chuỗi sai định dạng | Phân hoạch dữ liệu hợp lệ/không hợp lệ |
| **Xử lý lỗi không đầy đủ** | Nuốt exception, báo thành công dù thao tác lưu thất bại | Giả lập lỗi phụ thuộc, quan sát cả response và dữ liệu cuối |
| **Sai luồng bất đồng bộ** | Không đợi kết quả lưu, cập nhật trạng thái sớm | Test đồng bộ, nhất quán cuối và điều kiện hoàn tất |
| **Kiểm tra quyền ở sai tầng** | API tin `userId` do client gửi mà không đối chiếu chủ sở hữu | Test quyền âm, review ở ranh giới server |
| **Sai khác biệt nền tảng/thư viện** | Đọc nhầm đơn vị thời gian hoặc mặc định múi giờ | Test theo hợp đồng thư viện, phiên bản, vùng giờ |

**Review code** và **phân tích tĩnh** có thể bắt lỗi trước khi chạy; **unit test** kiểm chứng logic cô lập; **integration test** kiểm tra tương tác và ràng buộc; **system/end-to-end test** kiểm chứng luồng của người dùng. Không một cấp độ đơn lẻ đủ chứng minh toàn bộ hệ thống không có defect.

### 5.3. Cảnh giác với oracle đi cùng lỗi

Nếu cả code sản phẩm và mã test đều sao chép cùng biểu thức sai `quantity < 4`, phép thử có thể PASS dù quy tắc nghiệp vụ “tối đa bốn vé” bị vi phạm. Nên lấy kỳ vọng từ tiêu chí chấp nhận được duyệt, bảng giá trị độc lập hoặc tính chất bất biến rõ ràng.

Ví dụ, với quy tắc ghế, bất biến độc lập là:

~~~text
0 <= confirmed_tickets + active_holds <= event_capacity
~~~

Khi áp dụng bất biến cần định nghĩa **active holds** là giữ chỗ còn hiệu lực và cách tính tại một thời điểm nhất quán. Không nên gọi “số ghế còn lại trên giao diện” là nguồn chân lý duy nhất nếu giao diện có cache hoặc cập nhật bất đồng bộ.

## 6. Khiếm khuyết trong cấu hình: code không đổi, hành vi vẫn sai

Ứng dụng có thể chạy đúng trên máy phát triển nhưng sai ở môi trường thử nghiệm hoặc production do **giá trị cấu hình**, **quyền**, **cờ chức năng**, **thông số dịch vụ phụ thuộc** hoặc **biến môi trường**. Cấu hình là một phần của hệ thống cần được version, review và xác minh.

### 6.1. Ví dụ sai thời gian giữ chỗ

Quy tắc được duyệt: giữ ghế **10 phút tính từ thời điểm tạo giữ chỗ thành công**. Ứng dụng đọc giá trị cấu hình `HOLD_TTL_SECONDS` theo **giây**.

~~~yaml
# Giá trị minh họa đúng nếu ứng dụng đọc đơn vị giây:
HOLD_TTL_SECONDS: 600
~~~

Giả sử khi triển khai, cấu hình bị đặt thành:

~~~yaml
# Sai so với yêu cầu 10 phút:
HOLD_TTL_SECONDS: 60
~~~

Ở môi trường có giá trị 60, giữ chỗ hết hạn sau một phút dù code tính thời gian từ biến này hoàn toàn đúng. Một unit test chỉ gắn cứng TTL = 600 có thể PASS, trong khi **smoke/integration test trên cấu hình được triển khai** sẽ phát hiện khác biệt.

Khả năng khác là tài liệu cấu hình ghi “phút” còn code diễn giải “giây”. Khi đó vấn đề có thể nằm ở **hợp đồng cấu hình và cách hiện thực**, không nên kết luận một phía trước khi đối chiếu source-of-truth.

### 6.2. Những lỗi cấu hình phổ biến

| Nhóm | Minh họa | Rủi ro |
| --- | --- | --- |
| **Nhầm môi trường/endpoint** | Staging vô tình gọi dịch vụ thanh toán thật | Tạo giao dịch ngoài ý muốn, sai dữ liệu |
| **Nhầm đơn vị/giá trị** | Timeout cấu hình theo mili giây nhưng truyền giá trị tính bằng giây | Hết hạn quá sớm hoặc chờ quá lâu |
| **Feature flag không nhất quán** | Backend bật luồng mới, client vẫn dùng giao thức cũ | Trạng thái và hợp đồng giữa các tầng lệch nhau |
| **Múi giờ/locale** | Dùng giờ cục bộ ở server thay vì quy tắc đã thống nhất | Sai thời hạn, lịch hiển thị hoặc thời điểm kích hoạt |
| **Quyền và tài nguyên** | Tài khoản dịch vụ có quyền quá rộng hoặc thiếu quyền cần thiết | Rủi ro bảo mật, hoạt động bị chặn |
| **Thiếu biến cấu hình bắt buộc** | Ứng dụng ngầm dùng mặc định không an toàn | Hành vi khác nhau giữa môi trường |
| **Drift giữa các phiên bản** | Một node dùng thông số cũ sau rollout | Kết quả không nhất quán, lỗi chỉ xảy ra ở một số yêu cầu |

Không ghi giá trị bí mật như token, khóa truy cập hoặc mật khẩu vào tài liệu kiểm thử, log công khai hoặc bug report. Khi cần chứng minh cấu hình sai, ghi **tên khóa, môi trường, phiên bản và giá trị đã được phép chia sẻ**, che dữ liệu nhạy cảm.

### 6.3. Kiểm soát cấu hình như một sản phẩm công việc

Các thực hành giúp giảm khiếm khuyết:

1. **Cấu hình có schema:** kiểu, phạm vi, đơn vị, giá trị bắt buộc và kiểm tra lúc khởi động.
2. **Version và review:** theo dõi thay đổi config/infrastructure-as-code cùng release; giới hạn quyền sửa.
3. **Phân tách môi trường:** endpoints, tài khoản, dữ liệu thử và secret theo đúng môi trường.
4. **Kiểm tra sự nhất quán:** so sánh giá trị triển khai với cấu hình chuẩn được phê duyệt; phát hiện drift.
5. **Smoke test sau triển khai:** kiểm thử luồng sống còn trên **artifact và cấu hình thực đang chạy**.
6. **Quan sát và rollback:** ghi phiên bản cấu hình, có cảnh báo và phương án khôi phục phù hợp khi triển khai sai.

Một test PASS ở local chỉ hỗ trợ kết luận về **local**, không thay thế bằng chứng ở staging hoặc production-like. Đồng thời, không nên đưa dữ liệu giả lập hay lệnh gây tác động thật lên production chỉ để kiểm thử cấu hình.

## 7. Tình huống xuyên suốt: hệ thống giữ vé hội thảo

Để so sánh bốn tầng trên cùng một ngữ cảnh, giả sử nghiệp vụ đã phê duyệt các quy tắc minh họa:

- Hội thảo có **20 ghế**. Tổng số vé **đã xác nhận** và **đang giữ chỗ còn hiệu lực** không vượt quá 20.
- Mỗi yêu cầu được giữ **từ 1 đến 4 vé**, nếu còn đủ ghế và tài khoản có quyền đặt.
- Giữ chỗ chưa thanh toán hết hạn sau **10 phút kể từ lúc máy chủ xác nhận tạo giữ chỗ**; các giữ chỗ hết hạn không tiếp tục chiếm ghế.
- Một yêu cầu đặt vé thành công có ID giữ chỗ; hệ thống phải duy trì trạng thái ghế nhất quán và không xác nhận quá số lượng cho phép.

Những quy tắc này chỉ phục vụ ví dụ bài học. Hành vi thanh toán đang xử lý tại thời điểm hết hạn, chính sách hủy vé và định dạng mã lỗi cần đặc tả thêm nếu muốn kiểm tra chi tiết.

### 7.1. Một ma trận gắn defect với loại sản phẩm công việc

| ID | Tầng | Khiếm khuyết giả định | Tình huống bộc lộ | Quan sát/failure có thể gặp |
| --- | --- | --- | --- | --- |
| **REQ-01** | Yêu cầu | Bản yêu cầu cũ không quy định giữ chỗ còn hạn có được tính vào giới hạn 20 | Nhiều khách giữ chỗ và thanh toán ở thời điểm khác nhau | Thiết kế/test hiểu khác nhau, có thể vượt khả năng cung cấp hoặc khóa ghế quá mức |
| **DES-01** | Thiết kế | Đọc số ghế và tạo giữ chỗ bằng hai thao tác không bảo vệ cạnh tranh | Hai khách tranh ghế cuối | Cả hai cùng được xác nhận; tổng số vé vượt 20 |
| **COD-01** | Mã nguồn | Điều kiện hợp lệ dùng `1 <= quantity < 4` | Khách xin đúng 4 vé khi còn ít nhất 4 ghế | Từ chối yêu cầu hợp lệ |
| **CFG-01** | Cấu hình | `HOLD_TTL_SECONDS=60` thay vì 600 | Giữ chỗ sau hơn một phút và chưa tới 10 phút | Giữ chỗ bị hết hạn sớm trái quy tắc |

**Lưu ý quan trọng với REQ-01:** nếu bản yêu cầu cũ chưa xác định cách tính ghế, phải ghi vấn đề **thiếu yêu cầu** và làm rõ oracle. Khi đã có quy tắc mới được phê duyệt thì có thể thiết kế kiểm thử để chứng minh một hành vi hiện tại sai. Không thể lấy quy tắc vừa tự thêm vào và kết luận một phiên bản cũ chắc chắn có defect mà không xét baseline áp dụng.

### 7.2. Thiết kế test case cụ thể cho từng nhóm

| Test ID | Mục tiêu | Điều kiện và thao tác | Oracle/quan sát cần kiểm tra |
| --- | --- | --- | --- |
| **TC-REQ-01** | Xác nhận đặc tả đủ rõ cho giới hạn ghế | Review trạng thái `HOLD`, `CONFIRMED`, `EXPIRED`; đặt câu hỏi về yêu cầu đồng thời | Có quy tắc chuẩn cho cách tính ghế, trạng thái và thời điểm hết hạn; nếu thiếu thì ghi issue yêu cầu |
| **TC-DES-01** | Đảm bảo không giữ quá 20 ghế | 19 ghế đã dùng; hai yêu cầu giữ 1 ghế cuối được kích hoạt đồng thời | Tối đa **một** yêu cầu được chấp nhận; tổng giữ hợp lệ + đã xác nhận không vượt 20 |
| **TC-COD-01** | Kiểm biên số vé tối đa | Ít nhất 4 ghế còn trống; thử lượng 0, 1, 3, 4, 5 | Chỉ các lượng 1–4 hợp lệ theo giới hạn mỗi yêu cầu |
| **TC-CFG-01** | Xác minh thời gian giữ chỗ trong môi trường đã triển khai | Tạo giữ chỗ; dùng cơ chế đồng hồ kiểm thử/quan sát thời gian đủ tin cậy; kiểm tra trước/sau mốc 10 phút | Giữ chỗ còn hiệu lực trước hạn; chuyển trạng thái/hết chiếm ghế theo quy tắc khi quá hạn; kiểm tra giá trị cấu hình thật |

**TC-REQ-01 chủ yếu là hoạt động review tĩnh**, nên kết quả của nó là phát hiện vấn đề yêu cầu và quyết định làm rõ, không ép thành test runtime PASS/FAIL khi chưa có phần mềm. Các test runtime còn lại cần ghi rõ build, môi trường, tài khoản, dữ liệu, điểm đo và bằng chứng.

### 7.3. Khi các biểu hiện giống nhau, làm sao tìm đúng tầng?

Giả sử khách giữ chỗ bị hết hạn chỉ sau một phút. Có ít nhất ba giả thuyết:

1. **Yêu cầu:** bản đang áp dụng thực sự quy định một phút, còn người kiểm thử dùng tài liệu 10 phút cũ.
2. **Mã nguồn:** code dùng sai đơn vị thời gian hoặc tính từ mốc sớm hơn thời điểm tạo giữ chỗ.
3. **Cấu hình:** code dùng giây đúng nhưng môi trường triển khai `HOLD_TTL_SECONDS=60`.

Để phân biệt, kiểm tra **baseline yêu cầu**, phiên bản build, cấu hình đã triển khai, các timestamp của yêu cầu và trạng thái; sau đó thiết kế phép thử cô lập giả thuyết. Khi chưa có bằng chứng, bug report nên ghi “giữ chỗ hết hạn sau khoảng một phút, trái tiêu chí 10 phút” thay vì gán nguyên nhân “backend tính giờ sai”.

Tương tự, nếu vượt ghế, nguyên nhân có thể là thiết kế thiếu cơ chế nguyên tử, một implementation không tuân theo thiết kế đúng, hoặc một node dùng cấu hình giới hạn ghế sai. **Bước kiểm thử là phát hiện và mô tả failure; bước điều tra là tìm defect và xác nhận nguyên nhân.**

## 8. Phát hiện khiếm khuyết ở tầng phù hợp

### 8.1. Kiểm thử tĩnh và động bổ sung nhau

**Kiểm thử tĩnh** xem xét sản phẩm công việc **mà không thực thi chương trình**: review yêu cầu, walkthrough thiết kế, code review, phân tích tĩnh và kiểm tra manifest. Nó có thể phát hiện lỗi từ khi còn rẻ để sửa và tránh lan truyền. **Kiểm thử động** thực thi sản phẩm trong điều kiện xác định để quan sát hành vi, so sánh với oracle và tìm failure.

| Tầng | Cách phát hiện sớm (tĩnh) | Cách kiểm chứng bằng thực thi (động) |
| --- | --- | --- |
| Yêu cầu | Review ambiguity, consistency, decision table, acceptance criteria | Acceptance test, exploratory test dựa trên mục tiêu người dùng |
| Thiết kế | Review sơ đồ trạng thái/sequence, bất biến, phân tích lỗi phụ thuộc | Integration, concurrency, resilience, security test |
| Code | Review logic, phân tích tĩnh, quy tắc lint/type, kiểm tra diff | Unit, component, API, regression, boundary/negative test |
| Cấu hình | Review schema/default, diff deployment, kiểm tra policy | Smoke sau deploy, integration theo config, thử feature flag, quan sát runtime |

Không nên chờ failure mới bắt đầu quan tâm một lỗ hổng rõ ràng trong thiết kế quyền. Ngược lại, review tài liệu PASS cũng không chứng minh hiện thực và môi trường triển khai đúng.

### 8.2. Verification và validation giúp hỏi đúng câu

- **Verification:** các sản phẩm công việc có đáp ứng đặc tả/tiêu chí được xác định không? Ví dụ code thực thi giới hạn 1–4 vé đúng như hợp đồng, file cấu hình dùng TTL 600 giây đúng như chuẩn môi trường.
- **Validation:** sản phẩm và các quy tắc đã xác định có thực sự đáp ứng nhu cầu người sử dụng và mục đích kinh doanh không? Ví dụ quy tắc giữ chỗ 10 phút có phù hợp hành trình thanh toán thực tế, nhất là với người dùng cần thêm thời gian?

Một yêu cầu sai từ đầu có thể khiến mọi bài verification đều PASS nếu chỉ kiểm tra “đúng như yêu cầu”, nhưng validation vẫn phát hiện sản phẩm chưa phù hợp nhu cầu. Hai hướng kiểm tra bổ sung cho nhau; kết quả validation cần được chuyển thành quyết định yêu cầu chính thức trước khi dùng làm oracle runtime.

### 8.3. Lựa chọn cấp độ kiểm thử theo loại khiếm khuyết cần tìm

| Cấp độ / loại | Phù hợp để phát hiện | Giới hạn cần nhớ |
| --- | --- | --- |
| **Unit** | Toán tử, tính toán, biên, nhánh xử lý | Không chứng minh cấu hình triển khai hay tương tác dịch vụ đúng |
| **Integration/API** | Hợp đồng giữa thành phần, phân quyền phía server, lỗi timeout, cập nhật dữ liệu | Có thể dùng mock nên chưa phản ánh mọi điều kiện end-to-end |
| **System/end-to-end** | Luồng thực tế, trạng thái cuối, UI–API–DB nhất quán | Thường chậm và khó cô lập nguyên nhân; không bao phủ hết mọi tổ hợp |
| **Acceptance** | Sản phẩm có đáp ứng nhu cầu và tiêu chí nghiệp vụ | Cần người có thẩm quyền và oracle được thống nhất |
| **Security/performance/reliability** | Bảo mật, tải, đồng thời, phục hồi, độ sẵn sàng | Cần môi trường, công cụ, ngưỡng và kỹ năng phù hợp |
| **Smoke sau deploy** | Sai endpoint, feature flag, tài nguyên thiếu, cấu hình quan trọng | Chỉ chứng minh tập luồng ngắn đã kiểm tra, không thay regression chuyên sâu |

Khiếm khuyết cấu hình chỉ có ở một môi trường có thể cần một **bài kiểm tra nhỏ trên môi trường đúng** hơn là hàng trăm unit test. Khiếm khuyết yêu cầu có thể được phát hiện trong **15 phút review** mà không cần script tự động. Độ sâu kiểm thử do **rủi ro và khả năng quan sát** quyết định, không phải chỉ bởi loại file chứa defect.

## 9. Thiết kế một phép thử giúp định vị nguyên nhân

Để tránh lẫn việc “nhìn thấy lỗi” với “biết lỗi từ đâu”, người kiểm thử có thể áp dụng quy trình:

1. **Chốt oracle:** quy tắc chuẩn và phiên bản áp dụng; nếu thiếu hoặc mâu thuẫn, tạo câu hỏi làm rõ.
2. **Chọn đối tượng:** hàm, API, luồng nghiệp vụ hay cấu hình triển khai cần kiểm chứng.
3. **Chuẩn bị điều kiện:** dữ liệu, quyền, trạng thái, đồng hồ, bản build, feature flag và phụ thuộc cần kiểm soát.
4. **Thực hiện thao tác có thể tái hiện:** ghi input và thứ tự; với đồng thời/timeout phải mô tả cách kích hoạt.
5. **Quan sát đủ tầng:** kết quả API/UI, số bản ghi, trạng thái cuối, timestamp, log/trace liên quan.
6. **Phán định:** PASS nếu tất cả điểm đo bắt buộc khớp; FAIL nếu có sai lệch theo oracle tin cậy; BLOCKED khi không thể chạy; INCONCLUSIVE khi chứng cứ/oracle không đủ.
7. **Khoanh vùng giả thuyết:** phân biệt nguồn yêu cầu, thiết kế, code, config bằng so sánh baseline, môi trường, đơn vị đo và phép thử cô lập.

### 9.1. Ví dụ biên bản chạy TC-CFG-01

| Thuộc tính | Giá trị minh họa |
| --- | --- |
| Build/môi trường | Release thử nghiệm `v2.4.0-rc1`, staging |
| Quy tắc đã duyệt | Giữ chỗ hết hạn sau 600 giây kể từ khi máy chủ xác nhận tạo |
| Dữ liệu | Sự kiện còn 10 ghế, tài khoản thử được phép đặt, yêu cầu giữ một ghế |
| Thao tác | Tạo giữ chỗ tại mốc thời gian máy chủ T0; quan sát tại T0 + 70 giây |
| Kỳ vọng | Giữ chỗ vẫn còn hiệu lực ở T0 + 70 giây |
| Thực tế giả định | API trả trạng thái `EXPIRED` ở T0 + 70 giây |
| Kết luận | **FAIL**, nếu đồng hồ và trạng thái được đo đáng tin cậy |
| Bằng chứng | ID giữ chỗ, timestamp server, phản hồi API, phiên bản build/config đã được phép ghi nhận |

Sự sai lệch chứng minh hành vi **hết hạn sớm**. Để xác định CFG-01 là nguyên nhân thật, cần đối chiếu giá trị cấu hình đang hoạt động và hợp đồng đơn vị của code. Test trên đồng hồ ảo chỉ có ý nghĩa nếu ứng dụng và những thành phần liên quan thực sự dùng đồng hồ được điều khiển ấy; nếu không, dùng mốc server và cơ chế quan sát phù hợp.

### 9.2. Tách biệt lỗi sản phẩm với lỗi của phép thử

Một bài test tự động cũng là phần mềm và có thể mang defect:

- Dữ liệu fixture đã có giữ chỗ cũ nên số ghế khả dụng không đúng.
- Assertion lấy dữ liệu từ cache chưa cập nhật và đọc trước khi xử lý bất đồng bộ hoàn tất.
- Script dùng múi giờ hoặc đơn vị khác với server.
- Mock trả dữ liệu không đúng hợp đồng thật.
- Test oracle sao chép nhầm biểu thức từ implementation đang kiểm tra.

Nếu kết quả bất thường, kiểm tra lại điều kiện và công cụ đo **trước khi định vị defect**. Tuy nhiên, không nên mặc định “chắc do test flaky” để bỏ qua failure có nguy cơ lớn; cần có bằng chứng điều tra.

## 10. Ghi nhận và quản lý defect theo bằng chứng

Một báo cáo lỗi tốt giúp người khác tái hiện, đánh giá ảnh hưởng và sửa đúng vấn đề. Nó **không cần** suy đoán chính xác file hoặc dòng code.

### 10.1. Các trường nên có trong bug report

| Trường | Cách ghi hữu ích |
| --- | --- |
| **Tiêu đề** | Hành vi sai + điều kiện kích hoạt, ví dụ “Giữ chỗ hết hạn sớm sau ~60 giây khi TTL yêu cầu là 600 giây” |
| **Môi trường/bản build** | Phiên bản, môi trường, hệ điều hành hoặc trình duyệt nếu liên quan, cấu hình liên quan được phép chia sẻ |
| **Tiền điều kiện/dữ liệu** | Tài khoản thử, trạng thái hệ thống, số ghế, mã sự kiện, thời điểm bắt đầu |
| **Các bước tái hiện** | Thứ tự, input, API hoặc UI và mốc thời gian cần kiểm tra |
| **Kết quả kỳ vọng** | Quy tắc đã duyệt hoặc link tới tiêu chí chấp nhận; giá trị cụ thể |
| **Kết quả thực tế** | Quan sát thực tế, phản hồi, trạng thái và thời điểm, không pha với giả thuyết |
| **Bằng chứng** | ID yêu cầu, log, trace, bản ghi đã che dữ liệu nhạy cảm; ảnh/clip khi phù hợp |
| **Mức ảnh hưởng/độ ưu tiên** | Số người, luồng nghiệp vụ, dữ liệu hoặc an toàn bị tác động; đánh giá theo quy trình |
| **Khả năng tái hiện/hạn chế** | Số lần chạy, điều kiện có/không xảy ra; nếu chỉ lặp một lần cũng ghi rõ |
| **Giả thuyết nguyên nhân** | Ghi riêng là *cần xác minh* và đính kèm cơ sở nếu có |

### 10.2. Ví dụ báo cáo lỗi ngắn

~~~text
ID: BUG-TICKET-014
Tiêu đề: Giữ chỗ hết hạn sau khoảng 60 giây thay vì 600 giây trên staging
Build: v2.4.0-rc1
Điều kiện: tài khoản thử A, sự kiện E còn đủ ghế, không có giữ chỗ trước đó

Bước tái hiện:
1. Tạo yêu cầu giữ 1 ghế và lưu holdId, thời điểm T0 từ server.
2. Sau 70 giây tính từ T0, truy vấn trạng thái holdId.

Expected: giữ chỗ còn hiệu lực theo tiêu chí giữ 600 giây.
Actual: API báo EXPIRED sau khoảng 70 giây.
Evidence: holdId được ẩn bớt, request/response, timestamp server.
Impact: khách có thể mất chỗ trước khi hoàn tất thanh toán.
Cause hypothesis (chưa xác minh): TTL ở staging hoặc cách đọc đơn vị TTL.
~~~

Không đưa dữ liệu cá nhân thực, số thẻ, token hoặc secret cấu hình vào báo cáo. Nếu lỗi liên quan phân quyền hoặc thông tin nhạy cảm, chỉ dùng tài khoản và dữ liệu thử trong phạm vi được cho phép, đồng thời sử dụng kênh báo cáo phù hợp của tổ chức.

### 10.3. Severity, priority và tầng defect

- **Severity:** mức độ nghiêm trọng của hậu quả khi lỗi biểu hiện (ví dụ mất tiền, lộ dữ liệu, sai UI).
- **Priority:** mức độ khẩn cấp của việc xử lý trong bối cảnh release, số người bị tác động, cách khắc phục tạm và rủi ro.
- **Defect layer/origin:** phân loại vị trí hoặc nguồn gốc của điều sai (yêu cầu, thiết kế, code, cấu hình).

Ba thông tin này **khác nhau**. Lỗi cấu hình TTL có thể gây severity cao nếu khách mất giao dịch, nhưng không vì thế mà “mọi lỗi cấu hình đều high severity”. Vị trí defect không tự quyết định priority; cần đánh giá tác động và khả năng xảy ra trong ngữ cảnh thực tế.

### 10.4. Vòng đời phát hiện và sửa

Một luồng thường gặp:

~~~mermaid
flowchart LR
    A["Phát hiện / ghi nhận"] --> B["Triage: xác nhận và đánh giá"]
    B --> C["Phân tích nguyên nhân"]
    C --> D["Sửa sản phẩm công việc"]
    D --> E["Kiểm chứng bản sửa"]
    E --> F{"Đạt oracle?"}
    F -- "Không" --> C
    F -- "Có" --> G["Regression và đóng theo quy trình"]
~~~

Ở bước triage, một issue có thể bị đánh giá là **không phải defect**, **trùng lặp**, **yêu cầu còn mơ hồ**, hoặc cần thêm thông tin. Các nhãn và trạng thái thực tế khác nhau theo công cụ. Quan trọng là có **lý do và bằng chứng**; không xóa lịch sử phát hiện chỉ vì chưa xác minh được nguyên nhân.

Khi sửa một defect:

1. **Sửa đúng nguồn:** cập nhật yêu cầu, thiết kế, code, cấu hình hoặc nhiều hiện vật liên quan.
2. **Kiểm chứng lỗi gốc:** chạy lại điều kiện từng tạo failure để xác định biểu hiện đã được xử lý.
3. **Regression có mục tiêu:** thử các vùng liên quan, đặc biệt biên, tích hợp, trạng thái và môi trường từng bị ảnh hưởng.
4. **Quan sát sau triển khai:** nếu lỗi chỉ xuất hiện dưới tải hoặc trong cấu hình production-like, cần xác minh ở nơi thích hợp bằng cách an toàn.

Ví dụ nếu sửa `< 4` thành `<= 4`, phải test lại các giá trị 0, 1, 3, 4, 5; chỉ kiểm tra 4 PASS mà không xét 5 có thể bỏ sót việc sửa quá rộng khiến chấp nhận năm vé.

## 11. Phân tích nguyên nhân gốc: học từ defect, không quy trách nhiệm cá nhân

Phát hiện failure là điểm bắt đầu. **Root cause analysis (RCA)** đi sâu hơn để trả lời *vì sao khiếm khuyết được đưa vào*, *vì sao không được phát hiện sớm* và *kiểm soát nào nên thay đổi*.

Ví dụ chuỗi phân tích BUG-TICKET-014:

| Câu hỏi | Giả thuyết cần kiểm chứng |
| --- | --- |
| Vì sao giữ chỗ hết hạn sau một phút? | Môi trường đang dùng TTL = 60 giây |
| Vì sao TTL là 60? | File triển khai ghi giá trị sai hoặc script chuyển đổi đơn vị không đúng |
| Vì sao thay đổi ấy được đưa lên staging? | Cấu hình không có ràng buộc/đối chiếu với baseline được duyệt |
| Vì sao kiểm thử chưa phát hiện? | Regression chỉ chạy local với TTL gắn cứng 600; không có smoke test thời gian giữ chỗ |
| Cần cải thiện điều gì? | Schema có đơn vị rõ, review config, smoke kiểm tra TTL triển khai và liên kết requirement–test |

Những câu trên là **giả thuyết minh họa**, không phải kết luận nếu chưa có log, lịch sử deploy và dữ liệu xác minh. Tránh dừng ở “lập trình viên không cẩn thận”; một nguyên nhân hữu ích thường liên quan đến **sản phẩm công việc, quyết định và cơ chế kiểm soát** có thể sửa được.

### 11.1. Các biện pháp phòng ngừa tương ứng

| Tầng | Phòng ngừa khiếm khuyết | Phát hiện sớm | Kiểm chứng sau sửa |
| --- | --- | --- | --- |
| Yêu cầu | Mẫu tiêu chí chấp nhận, quy tắc biên, người duyệt nghiệp vụ, quản lý phiên bản | Review, decision table, ví dụ phản chứng | Cập nhật oracle và acceptance test |
| Thiết kế | Bất biến, đánh giá đồng thời, ranh giới tin cậy, thiết kế phục hồi | Review kiến trúc, sơ đồ trạng thái, threat model | Integration/concurrency/resilience test |
| Code | Coding standard, type safety, review diff, kiểm tra tự động | Static analysis, unit, test biên | Unit + regression, kiểm tra nhánh liên quan |
| Cấu hình | Schema, config as code, phân quyền, kiểm soát drift, triển khai từng bước | Review config, validation khi khởi động | Smoke trên cấu hình đã triển khai, giám sát |

Nếu defect xuất hiện lặp lại ở nhiều sản phẩm công việc, kiểm tra cả **chuỗi truyền đạt thông tin**. Chẳng hạn sửa tài liệu yêu cầu mà không thông báo cho người quản lý cấu hình có thể dẫn đến “code đúng bản mới, config giữ bản cũ”.

## 12. Mức bao phủ và ưu tiên kiểm thử theo rủi ro khiếm khuyết

Không thể chứng minh “không có bug” chỉ bằng số lượng test case. Thay vào đó, hãy liên kết **yêu cầu – thiết kế – code – cấu hình – rủi ro – bằng chứng kiểm thử**.

| Rủi ro chính | Tầng thường cần xem xét | Phép kiểm chứng trọng tâm | Bằng chứng cần có |
| --- | --- | --- | --- |
| Vượt số ghế gây bán quá khả năng | Yêu cầu + thiết kế + code | Bất biến số ghế, test đồng thời và rollback | Dữ liệu cuối không vượt sức chứa |
| Khách hợp lệ bị từ chối ở biên | Yêu cầu + code | Bảng biên 0, 1, 3, 4, 5 | Expected/actual cho từng input |
| Giữ chỗ hết hạn sớm hoặc quá muộn | Yêu cầu + code + cấu hình | Kiểm giá trị TTL, mốc thời gian và trạng thái | Version, timestamp, cấu hình hiệu lực |
| Người khác đọc dữ liệu đặt vé | Yêu cầu + thiết kế quyền + code/config | API test hai tài khoản, kiểm soát ranh giới | Phản hồi không lộ thông tin trái quyền |
| Thanh toán bị xử lý lặp | Thiết kế + code + phụ thuộc | Retry/idempotency theo hợp đồng | Số giao dịch, ID, trạng thái đơn |

Hãy ưu tiên theo **khả năng xảy ra và mức độ tác động**; ví dụ rủi ro vượt ghế, thu tiền trùng hay lộ dữ liệu có thể cần kiểm thử sâu hơn lỗi trình bày không làm cản trở tác vụ. Tầng defect dự đoán chỉ **gợi ý nơi tìm bằng chứng**, không phải kết luận về nguyên nhân.

Một báo cáo tiến độ có ích có thể viết:

> “Đã review quy tắc giữ chỗ và thiết kế xử lý đồng thời; đã PASS các trường hợp biên số vé ở unit. Chưa có bằng chứng rằng staging duy trì TTL đúng 600 giây và chưa hoàn thành test đồng thời tại ghế cuối. Hai rủi ro này vẫn mở trước khi kết luận đủ điều kiện phát hành.”

Cách báo cáo ấy giàu thông tin hơn “95% test PASS” khi những rủi ro có tác động lớn chưa được kiểm chứng. Một defect đã được sửa cũng không làm rủi ro biến mất hoàn toàn; cần xác định **phạm vi bằng chứng**, giới hạn môi trường và rủi ro còn lại.

## 13. Bài tập thực hành: phân loại và thiết kế phép thử

Một đội xây dựng dịch vụ đặt chỗ cho lớp học có **30 chỗ**. Bản quy tắc đã duyệt nêu:

- Mỗi tài khoản có thể đặt **từ 1 đến 3 chỗ trong một yêu cầu**.
- Tổng số chỗ **đã xác nhận** và **đang giữ hợp lệ** không vượt quá 30.
- Giữ chỗ chưa được xác nhận hết hạn sau **5 phút kể từ khi tạo thành công**.
- Người dùng chỉ xem được chi tiết đặt chỗ của chính mình.

Các hiện tượng/phát hiện trong quá trình phát triển:

**A.** Tài liệu phân tích cũ viết “giữ chỗ tạm thời một thời gian ngắn” và không mô tả sau khi hết hạn chỗ có được trả lại không.

**B.** Trong sơ đồ thiết kế, hai yêu cầu song song cùng đọc “còn 1 chỗ”, sau đó đều được chấp nhận mà không có cơ chế bảo vệ cập nhật.

**C.** Đoạn code validation chấp nhận `1 <= seats < 3`; khách đặt đúng 3 chỗ trong điều kiện còn đủ chỗ bị từ chối.

**D.** Môi trường staging dùng `HOLD_TTL_SECONDS=30` trong khi yêu cầu được duyệt là 5 phút.

**E.** UI ẩn nút “Xem chi tiết của người khác”, nhưng API chưa kiểm tra quyền sở hữu khi đọc bản ghi.

### Yêu cầu bài tập

1. Phân loại từng mục A–E vào tầng yêu cầu, thiết kế, code hoặc cấu hình; chỉ ra mục nào có thể liên quan nhiều tầng.
2. Viết **oracle và tối thiểu ba trường hợp biên** cho quy tắc số chỗ mỗi yêu cầu.
3. Thiết kế một phép thử **cạnh tranh ghế cuối** có tiền điều kiện, thao tác, quan sát, kỳ vọng và kết luận.
4. Với D, giải thích vì sao unit test với TTL 300 giây PASS vẫn chưa đủ.
5. Với E, nêu bằng chứng để xác nhận failure và giải thích vì sao ẩn nút UI không phải kiểm soát quyền thích hợp.

### Lời giải định hướng

**1. Phân loại:** A là khiếm khuyết/thiếu sót **yêu cầu** ở bản cũ; cần đối chiếu xem đã được thay bằng baseline mới chưa. B là **thiết kế** thiếu bảo vệ cạnh tranh, có thể dẫn đến defect trong code nếu hiện thực đúng thiết kế sai. C là defect **code** nếu `< 3` được dùng để chặn trường hợp 3. D là khiếm khuyết **cấu hình** nếu ứng dụng thực sự đọc TTL theo giây và môi trường phải dùng 300. E là khiếm khuyết **thiết kế phân quyền** hoặc **code hiện thực** tùy nơi phát sinh thiếu sót; API trực tiếp mới là ranh giới cần thực thi kiểm tra chủ sở hữu.

**2. Oracle số chỗ:** các giá trị hợp lệ là số nguyên 1, 2, 3 khi tài khoản hợp lệ và còn đủ chỗ. Giá trị 0 hoặc 4 phải bị từ chối theo giới hạn số chỗ; nếu có đầu vào dạng chuỗi hoặc số thập phân thì cần hợp đồng kiểu dữ liệu để phán định chi tiết. Ba biên thiết yếu: 0, 1, 3, 4 (bốn giá trị giúp kiểm tra cả hai biên). Nếu 3 bị từ chối khi còn ít nhất 3 chỗ thì test FAIL.

**3. Thử ghế cuối:**

| Thành phần | Mô tả |
| --- | --- |
| Đối tượng | Tính nhất quán số chỗ khi đặt đồng thời |
| Điều kiện | Lớp có 30 chỗ; đã có 29 chỗ được xác nhận/giữ hợp lệ; hai tài khoản thử đủ quyền; môi trường cho phép gửi đồng thời |
| Thao tác | Hai tài khoản cùng yêu cầu giữ 1 chỗ cuối; quan sát sau khi cả hai yêu cầu hoàn tất |
| Kỳ vọng | Tối đa một yêu cầu được chấp nhận; tổng số chỗ đã giữ hợp lệ và xác nhận không vượt 30 |
| Quan sát | Trạng thái hai request, ID giữ chỗ, trạng thái và số chỗ cuối trong dữ liệu nguồn có thẩm quyền |
| Kết luận | PASS nếu tất cả điều kiện kỳ vọng thỏa; FAIL nếu cả hai được chấp nhận dẫn đến 31 chỗ; BLOCKED nếu không tạo được điều kiện cần thử |

**4. Với D:** unit test truyền trực tiếp TTL = 300 có thể xác minh công thức đúng nhưng không kiểm tra **giá trị 30 trên staging**. Cần xác định cấu hình đã triển khai, gọi luồng giữ chỗ ở môi trường thử và kiểm tra trạng thái trước/sau mốc 5 phút bằng đồng hồ và ID tin cậy. Nếu hợp đồng giá trị cấu hình khác giả định, làm rõ trước khi gán nguyên nhân.

**5. Với E:** chuẩn bị hai tài khoản A và B cùng bản ghi do B sở hữu, dùng A gửi yêu cầu đọc ID của B tới API trong môi trường được phép; ghi phản hồi và kiểm tra không trả dữ liệu trái quyền theo quy tắc đã duyệt. Nếu API thực sự trả chi tiết của B cho A, đó là failure phân quyền. Ẩn nút chỉ ảnh hưởng giao diện, không ngăn được client khác gửi request; server phải thực thi kiểm tra quyền ở ranh giới được thiết kế.

## 14. Checklist thực hành trước khi đóng một defect

- [ ] **Baseline đúng:** đã xác định yêu cầu và phiên bản có hiệu lực, thay đổi chủ đích hoặc quy tắc còn thiếu?
- [ ] **Bằng chứng rõ:** expected, actual, tiền điều kiện, bước tái hiện, build, môi trường và ID/thời điểm liên quan?
- [ ] **Không nhầm failure với nguyên nhân:** đã tách biểu hiện khỏi giả thuyết về tài liệu, thiết kế, code, cấu hình?
- [ ] **Ranh giới kiểm thử đúng:** đã review sản phẩm công việc và chạy ở cấp độ phù hợp?
- [ ] **Biên và trạng thái:** đã xem xét các giá trị biên, quyền, đồng thời, timeout và đường lỗi liên quan?
- [ ] **Cấu hình triển khai:** đã kiểm tra đơn vị, giá trị hiệu lực, feature flag, endpoint và sự khác biệt môi trường?
- [ ] **Defect đã sửa ở nơi cần thiết:** các hiện vật bị ảnh hưởng có được cập nhật nhất quán?
- [ ] **Regression có mục tiêu:** đã chạy lại phép thử gốc và các tình huống kề cận, bao gồm trường hợp âm?
- [ ] **Rủi ro còn lại:** đã ghi điều chưa kiểm tra, bằng chứng hạn chế và người chịu trách nhiệm quyết định?

**Ghi nhớ:** **failure** cho biết hệ thống đã hành xử sai trong điều kiện nào; **defect** là điều sai hoặc thiếu trong một hay nhiều sản phẩm công việc; **error** là sai sót con người có thể đã tạo ra khiếm khuyết ấy. Tìm đúng tầng **yêu cầu – thiết kế – mã nguồn – cấu hình** giúp kiểm thử sớm hơn, báo lỗi chính xác hơn và sửa lỗi bền vững hơn. Kết luận chỉ nên mạnh tương xứng với **oracle, điều kiện và bằng chứng thực tế**.
