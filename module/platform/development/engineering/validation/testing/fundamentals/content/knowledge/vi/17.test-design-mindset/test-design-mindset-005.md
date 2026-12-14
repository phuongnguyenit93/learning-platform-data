# Mô hình trạng thái và các chuyển đổi được phép hoặc bị cấm

Nhiều chức năng phần mềm không chỉ nhận một đầu vào rồi trả về một kết quả độc lập. Chúng duy trì trạng thái và thay đổi trạng thái sau mỗi sự kiện hoặc thao tác. Một đơn hàng có thể lần lượt ở trạng thái mới tạo, đã xác nhận, đang giao, đã giao hoặc đã hủy. Một tài khoản có thể đang hoạt động, bị khóa hoặc chờ xác minh. Một lượt đăng ký khóa học có thể đang chờ, được xác nhận, bị từ chối hoặc đã hủy. Cùng một thao tác có thể hợp lệ ở trạng thái này nhưng bị cấm ở trạng thái khác.

**Mô hình trạng thái (state model)** mô tả các trạng thái mà đối tượng hoặc hệ thống có thể ở trong đó và những sự kiện làm nó chuyển từ trạng thái này sang trạng thái khác. Dựa trên mô hình, người kiểm thử có thể xác định đường đi hợp lệ, chuyển đổi không hợp lệ, điều kiện cho phép chuyển đổi, tác động đi kèm và những trạng thái cần được kiểm chứng.

Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect và failure đến verification, validation, cấp độ và loại kiểm thử. Người học thực hành thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào việc dùng mô hình trạng thái để thiết kế ca kiểm thử cho cả chuyển đổi được phép và chuyển đổi bị cấm.

Sau bài học, người học có thể:

- Giải thích trạng thái, sự kiện, chuyển đổi, guard, action và trạng thái đầu/cuối.
- Xây dựng mô hình trạng thái từ yêu cầu, quy tắc nghiệp vụ và vòng đời đối tượng.
- Phân biệt trạng thái với dữ liệu, nhãn giao diện và lịch sử sự kiện.
- Xác định chuyển đổi được phép, chuyển đổi bị cấm và điều kiện biên.
- Thiết kế bảng chuyển đổi và sơ đồ trạng thái dễ kiểm tra.
- Áp dụng state coverage, transition coverage, transition-pair coverage và kiểm thử chuỗi chuyển đổi.
- Kiểm tra hành vi khi nhận sự kiện không hợp lệ, lặp lại, đến trễ hoặc đồng thời.
- Xác minh bất biến và side effect sau mỗi chuyển đổi.
- Chọn dữ liệu, tiền điều kiện và cách reset để ca kiểm thử có thể tái lập.

## 1. Trạng thái và chuyển đổi là gì?

**Trạng thái (state)** mô tả tình trạng có ý nghĩa của một đối tượng tại một thời điểm. Trạng thái quyết định những hành động nào được phép, dữ liệu nào được xem là hợp lệ và hệ thống cần phản hồi ra sao.

**Sự kiện (event)** là điều xảy ra hoặc yêu cầu được gửi đến, có thể kích hoạt một chuyển đổi. Ví dụ: người dùng gửi đơn, thanh toán được xác nhận, nhân viên duyệt yêu cầu, bộ đếm hết thời gian hoặc dịch vụ bên ngoài gửi kết quả.

**Chuyển đổi trạng thái (state transition)** là sự thay đổi từ trạng thái hiện tại sang trạng thái mới khi một sự kiện được chấp nhận và các điều kiện liên quan được thỏa mãn.

Ví dụ với đơn hàng:

- Đơn hàng ở trạng thái **NEW**.
- Sự kiện **confirm** được gửi.
- Nếu thông tin đơn hợp lệ và hàng có thể được giữ, đơn chuyển sang **CONFIRMED**.
- Hệ thống ghi nhận thời điểm xác nhận và giữ số lượng hàng tương ứng.

Có thể mô tả một chuyển đổi bằng ký hiệu:

~~~text
Trạng thái hiện tại -- sự kiện [điều kiện] / hành động --> trạng thái mới

NEW -- confirm [orderValid && stockAvailable] / reserveStock --> CONFIRMED
~~~

Trong đó:

- Trạng thái hiện tại xác định điểm bắt đầu.
- Sự kiện cho biết điều gì kích hoạt xử lý.
- Guard là điều kiện phải đúng để chuyển đổi được phép.
- Action là tác động được thực hiện khi chuyển đổi thành công.
- Trạng thái mới là kết quả sau chuyển đổi.

Một mô hình hữu ích phải thể hiện được những thành phần có ý nghĩa với yêu cầu. Không phải hệ thống nào cũng cần mô hình hóa mọi biến nội bộ. Chỉ đưa vào mô hình những trạng thái, sự kiện và điều kiện có ảnh hưởng đến hành vi cần kiểm chứng.

## 2. Vì sao mô hình trạng thái hữu ích cho kiểm thử?

Kiểm thử theo từng màn hình hoặc từng API có thể bỏ sót lỗi chỉ xuất hiện sau một chuỗi thao tác. Một thao tác riêng lẻ có thể hoạt động đúng, nhưng trạng thái trước đó khiến thao tác đó không còn hợp lệ.

Ví dụ, chức năng hủy đơn hàng có thể hoạt động khi đơn ở trạng thái **NEW**, nhưng hệ thống vẫn cho hủy sau khi đơn đã giao. Nếu chỉ kiểm tra nút hủy trên một trang, nhóm có thể bỏ sót chuyển đổi bị cấm ở các trạng thái khác.

Mô hình trạng thái giúp:

- Liệt kê các trạng thái hợp lệ của đối tượng.
- Xác định thao tác được phép ở từng trạng thái.
- Tìm các chuyển đổi không được phép nhưng có thể xảy ra do lỗi.
- Thiết kế chuỗi thao tác để kiểm tra hành vi sau nhiều bước.
- Xác định điều kiện biên, trạng thái kết thúc và sự kiện lặp.
- Kiểm tra các tác động phụ như cập nhật dữ liệu, gửi thông báo hoặc giải phóng tài nguyên.
- Đánh giá độ bao phủ theo trạng thái và chuyển đổi thay vì chỉ đếm số test case.

Mô hình đặc biệt hữu ích cho workflow, đơn hàng, thanh toán, tài khoản, đăng ký, phê duyệt, đặt chỗ, quy trình xử lý hồ sơ và các hệ thống bất đồng bộ.

## 3. Các thành phần của mô hình trạng thái

### 3.1. Tập trạng thái

Trước tiên, xác định những trạng thái có ý nghĩa. Tên trạng thái nên mô tả tình trạng của đối tượng, không chỉ mô tả nút bấm hoặc hành động.

Ví dụ vòng đời đăng ký khóa học:

| Trạng thái | Ý nghĩa |
| --- | --- |
| **DRAFT** | Yêu cầu đăng ký mới được tạo nhưng chưa gửi. |
| **SUBMITTED** | Học viên đã gửi yêu cầu, đang chờ kiểm tra. |
| **CONFIRMED** | Đăng ký đã được xác nhận và giữ chỗ. |
| **REJECTED** | Yêu cầu bị từ chối. |
| **CANCELLED** | Đăng ký đã được hủy theo quy tắc. |
| **COMPLETED** | Học viên đã hoàn tất khóa học. |

Không nên tạo một trạng thái riêng cho mọi thông báo hoặc thao tác nếu chúng không biểu thị một tình trạng khác biệt có ý nghĩa. Ví dụ, “đã gửi email nhắc nhở” có thể là một sự kiện hoặc thuộc tính lịch sử, không nhất thiết là trạng thái của đăng ký.

### 3.2. Trạng thái đầu và trạng thái kết thúc

**Trạng thái đầu (initial state)** là trạng thái đối tượng bắt đầu vòng đời trong phạm vi mô hình. **Trạng thái kết thúc (final/terminal state)** là trạng thái mà theo quy tắc, vòng đời hoặc một quy trình đã hoàn tất và không còn chuyển tiếp thông thường.

Ví dụ, một yêu cầu có thể bắt đầu ở **DRAFT**. **COMPLETED**, **CANCELLED** hoặc **REJECTED** có thể là trạng thái kết thúc của một quy trình cụ thể. Tuy nhiên, không nên mặc định mọi trạng thái kết thúc đều không thể thay đổi trong mọi hệ thống. Có thể có quy trình mở lại, khiếu nại hoặc hoàn tác được phê duyệt. Nếu tồn tại, đó là chuyển đổi riêng cần được mô tả.

### 3.3. Sự kiện

Sự kiện có thể đến từ:

- Người dùng thực hiện thao tác.
- Một thành phần nội bộ gửi lệnh.
- Một dịch vụ bên ngoài trả kết quả.
- Bộ lập lịch hoặc bộ đếm thời gian phát sự kiện.
- Một sự kiện nghiệp vụ khác xảy ra.
- Hệ thống phát hiện điều kiện tự động.

Ví dụ: **submit**, **approve**, **reject**, **cancel**, **paymentSucceeded**, **paymentFailed**, **timeout**. Sự kiện cần có ý nghĩa rõ và không nên nhập nhằng với trạng thái. **APPROVE** là sự kiện hoặc lệnh; **APPROVED** là trạng thái sau khi được chấp nhận.

### 3.4. Guard – điều kiện bảo vệ chuyển đổi

Guard là biểu thức hoặc điều kiện cần đúng để chuyển đổi được thực hiện. Nếu guard sai, hệ thống phải xử lý theo quy tắc đã định: từ chối, giữ nguyên trạng thái, trả lỗi, yêu cầu bổ sung thông tin hoặc đưa vào quy trình khác.

Ví dụ:

- Chỉ được xác nhận đăng ký khi tài khoản đang hoạt động.
- Chỉ được hủy trước thời điểm khóa học bắt đầu.
- Chỉ được hoàn tiền khi giao dịch đã thu tiền và đáp ứng chính sách hoàn.
- Chỉ được duyệt yêu cầu khi người duyệt có quyền và chưa tự duyệt yêu cầu của mình.

Guard cần được kiểm thử cả hai phía: điều kiện đúng để chuyển đổi thành công và điều kiện sai để xác nhận chuyển đổi bị từ chối.

### 3.5. Action – hành động đi kèm chuyển đổi

Action là tác động được thực hiện khi chuyển đổi xảy ra. Action có thể cập nhật dữ liệu, ghi lịch sử, giữ hoặc giải phóng tài nguyên, gửi thông báo, phát sự kiện hoặc gọi hệ thống khác.

Ví dụ khi đăng ký chuyển từ **SUBMITTED** sang **CONFIRMED**:

- Ghi trạng thái xác nhận.
- Giảm số chỗ còn lại hoặc tạo reservation.
- Ghi thời điểm xác nhận và người thực hiện.
- Phát sự kiện đăng ký đã xác nhận.

Kiểm thử cần xác minh cả trạng thái mới lẫn action. Trạng thái có thể được cập nhật đúng nhưng thông báo không được gửi; hoặc thông báo được gửi dù giao dịch đã rollback. Đây đều là lỗi cần xem xét.

### 3.6. Sự kiện không hợp lệ

Một sự kiện có thể không được hỗ trợ ở trạng thái hiện tại. Ví dụ, **completeCourse** không hợp lệ khi đăng ký vẫn ở **DRAFT**. Mô hình cần chỉ ra cách hệ thống xử lý trường hợp này.

Tùy hợp đồng, hệ thống có thể:

- Từ chối với lỗi nghiệp vụ rõ ràng.
- Trả mã trạng thái hoặc phản hồi phù hợp.
- Giữ nguyên trạng thái và không tạo side effect.
- Ghi nhận nỗ lực bị từ chối nếu chính sách yêu cầu audit.
- Chuyển sang một quy trình ngoại lệ được xác định.

Không được tự suy diễn rằng mọi sự kiện không hợp lệ đều phải làm ứng dụng trả HTTP 400 hoặc ném exception. Hành vi đúng phải dựa trên yêu cầu và hợp đồng của hệ thống.

## 4. Xây dựng mô hình trạng thái từ yêu cầu

Mô hình tốt bắt đầu từ test basis như user story, quy tắc nghiệp vụ, tiêu chí chấp nhận, thiết kế hoặc tài liệu quy trình. Không nên tự tạo trạng thái chỉ dựa trên nhãn đang hiển thị trên giao diện.

### 4.1. Xác định đối tượng có vòng đời

Đặt câu hỏi:

- Đối tượng nào duy trì trạng thái?
- Ai hoặc thành phần nào có thể thay đổi trạng thái?
- Trạng thái nào có ý nghĩa đối với nghiệp vụ?
- Vòng đời bắt đầu và kết thúc ở đâu?
- Có nhiều loại đối tượng với vòng đời khác nhau không?

Ví dụ, đơn hàng, thanh toán và giao hàng có thể là ba đối tượng riêng với các state model riêng. Không nên gộp tất cả thành một trường trạng thái nếu chúng có vòng đời độc lập.

### 4.2. Thu thập các sự kiện và hành động

Từ yêu cầu, liệt kê những sự kiện có thể xảy ra và nguồn phát sinh. Xác định sự kiện do người dùng khởi tạo, hệ thống tự động tạo hay dịch vụ ngoài gửi tới.

Ví dụ với quy trình phê duyệt:

- Người tạo gửi yêu cầu.
- Người quản lý phê duyệt hoặc từ chối.
- Người tạo rút yêu cầu.
- Hệ thống tự đóng yêu cầu khi hết hạn.

Với mỗi sự kiện, hỏi nó có hợp lệ ở tất cả trạng thái không, hay chỉ một số trạng thái nhất định.

### 4.3. Xác định guard và quyền

Không chỉ trạng thái hiện tại quyết định chuyển đổi. Quyền, dữ liệu và điều kiện thời gian cũng có thể ảnh hưởng.

Ví dụ, một yêu cầu ở **SUBMITTED** có thể được phê duyệt nếu:

- Người thực hiện có vai trò approver.
- Yêu cầu thuộc phạm vi người đó được phép duyệt.
- Người duyệt không phải người tạo nếu chính sách phân tách nhiệm vụ.
- Yêu cầu chưa hết hạn và chưa bị rút.

Các guard này nên được mô tả độc lập để có thể thiết kế test case cho từng điều kiện và tổ hợp quan trọng.

### 4.4. Xác định action và hậu điều kiện

Với mỗi chuyển đổi hợp lệ, ghi các action và hậu điều kiện:

- Trạng thái mới là gì?
- Dữ liệu nào thay đổi?
- Dữ liệu nào không được thay đổi?
- Tài nguyên nào được cấp phát hoặc giải phóng?
- Có sự kiện hoặc thông báo nào được phát?
- Nếu action thất bại giữa chừng, hệ thống rollback hay bù trừ thế nào?

### 4.5. Xác nhận các trường hợp chưa rõ

Các câu hỏi thường gặp:

- Có được mở lại một yêu cầu đã từ chối không?
- Có được hủy sau khi đã xác nhận không?
- Hủy lặp có trả thành công idempotent hay bị từ chối?
- Sự kiện đến trễ có được áp dụng không?
- Người dùng có thể rút yêu cầu trong khi người duyệt đang xử lý không?
- Trạng thái có tự chuyển khi hết thời gian không?

Ghi các câu hỏi chưa được quyết định và xác nhận với chủ sở hữu nghiệp vụ. Không tự chọn hành vi vì thấy nó “hợp lý” về mặt kỹ thuật.

## 5. Biểu diễn mô hình bằng sơ đồ và bảng chuyển đổi

Sơ đồ giúp nhìn tổng thể đường đi, còn bảng chuyển đổi giúp kiểm tra từng sự kiện và điều kiện một cách có hệ thống. Hai cách biểu diễn bổ sung cho nhau.

### 5.1. Sơ đồ trạng thái đơn giản

Ví dụ vòng đời đăng ký khóa học:

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: submit
    SUBMITTED --> CONFIRMED: approve [eligible and seats available]
    SUBMITTED --> REJECTED: reject [policy not met]
    SUBMITTED --> CANCELLED: withdraw
    CONFIRMED --> CANCELLED: cancel [before deadline]
    CONFIRMED --> COMPLETED: complete
    REJECTED --> [*]
    CANCELLED --> [*]
    COMPLETED --> [*]
~~~

Đây là mô hình minh họa. Trong hệ thống thực, các điều kiện như hết chỗ, thời hạn, thanh toán hoặc quyền có thể tạo thêm chuyển đổi hoặc nhánh. Nếu trạng thái **REJECTED** có thể khiếu nại hoặc gửi lại, cần bổ sung đường đi theo chính sách.

### 5.2. Bảng chuyển đổi

Một bảng chuyển đổi ghi trạng thái hiện tại, sự kiện, guard, trạng thái tiếp theo và action. Ví dụ:

| Trạng thái hiện tại | Sự kiện | Guard | Trạng thái tiếp theo | Action chính |
| --- | --- | --- | --- | --- |
| DRAFT | submit | Dữ liệu hợp lệ | SUBMITTED | Ghi thời điểm gửi |
| SUBMITTED | approve | Đủ điều kiện và còn chỗ | CONFIRMED | Giữ chỗ, ghi người duyệt, phát sự kiện |
| SUBMITTED | reject | Có căn cứ từ chối | REJECTED | Ghi lý do và người duyệt |
| SUBMITTED | withdraw | Người tạo được phép rút | CANCELLED | Ghi thời điểm rút |
| CONFIRMED | cancel | Trước hạn hủy | CANCELLED | Giải phóng chỗ, ghi lý do |
| CONFIRMED | complete | Đã hoàn tất khóa học | COMPLETED | Ghi kết quả hoàn thành |

Các tổ hợp không có trong bảng không mặc nhiên được phép. Chúng cần được xem là không hợp lệ hoặc chưa được đặc tả cho đến khi quy tắc được xác nhận. Khi thiết kế test, cần kiểm tra cả các ô được định nghĩa và một số ô bị cấm có rủi ro cao.

### 5.3. Bảng quyết định cho guard

Một chuyển đổi có thể phụ thuộc nhiều điều kiện. Bảng quyết định giúp xác định các tổ hợp:

| Tài khoản hoạt động | Đủ tiên quyết | Còn chỗ | Kết quả khi submit |
| --- | --- | --- | --- |
| Có | Có | Có | Cho phép đi tiếp quy trình |
| Có | Có | Không | Từ chối do hết chỗ |
| Có | Không | Có | Từ chối do thiếu tiên quyết |
| Không | Có | Có | Từ chối do tài khoản không hoạt động |
| Không | Không | Không | Từ chối; lý do ưu tiên theo quy tắc nghiệp vụ |

Bảng cần thể hiện cả tổ hợp có thể xảy ra và cách ưu tiên nếu nhiều điều kiện sai cùng lúc. Nếu hệ thống trả nhiều lỗi đồng thời, kết quả mong đợi có thể là một tập lỗi thay vì một lý do duy nhất.

## 6. Chuyển đổi được phép và chuyển đổi bị cấm

Đây là trọng tâm khi thiết kế test case dựa trên mô hình trạng thái. Kiểm thử cần chứng minh hệ thống chấp nhận đúng chuyển đổi hợp lệ và ngăn các chuyển đổi không hợp lệ.

### 6.1. Kiểm tra chuyển đổi được phép

Với mỗi chuyển đổi hợp lệ, xác minh:

- Đúng trạng thái nguồn.
- Đúng sự kiện.
- Guard được thỏa mãn.
- Đúng trạng thái đích.
- Action được thực hiện đúng và đủ.
- Bất biến vẫn được duy trì.
- Kết quả được trả về hoặc hiển thị đúng.

Ví dụ: đăng ký ở **SUBMITTED**, học viên đủ tiên quyết, khóa học còn chỗ và người duyệt có quyền. Khi nhận **approve**, trạng thái chuyển sang **CONFIRMED**, một chỗ được giữ, lịch sử duyệt được ghi và sự kiện xác nhận được phát theo hợp đồng.

### 6.2. Kiểm tra chuyển đổi bị cấm

Với mỗi chuyển đổi bị cấm quan trọng, xác minh:

- Hệ thống từ chối hoặc xử lý theo quy tắc.
- Trạng thái không chuyển sang trạng thái đích không hợp lệ.
- Dữ liệu và tài nguyên không bị thay đổi sai.
- Không phát thông báo hoặc sự kiện thành công.
- Lý do từ chối phù hợp và không tiết lộ thông tin nhạy cảm.
- Hành động hợp lệ tiếp theo vẫn có thể thực hiện nếu chính sách cho phép.

Ví dụ, yêu cầu ở **DRAFT** không thể nhận **complete**. Hệ thống phải từ chối và không ghi nhận hoàn thành, không phát chứng nhận và không cập nhật kết quả học tập.

### 6.3. Chuyển đổi bị cấm không đồng nghĩa hệ thống phải crash

Một sự kiện không hợp lệ thường là đầu vào có thể dự đoán được, cần được xử lý an toàn. Trừ khi có yêu cầu khác, hệ thống không nên crash, để lại trạng thái dở dang hoặc tạo side effect một phần.

Tuy nhiên, cách phản hồi cụ thể phụ thuộc hợp đồng: trả lỗi nghiệp vụ, no-op, trả kết quả idempotent hoặc ghi nhận yêu cầu bị từ chối. Test cần xác minh hành vi đã thống nhất, không áp đặt một mã lỗi chung cho mọi sản phẩm.

### 6.4. Kiểm tra sự kiện lặp

Một sự kiện có thể được gửi nhiều lần do người dùng nhấn nút hai lần, client retry hoặc message broker giao lại. Cần xác định hệ thống có bảo đảm idempotency không.

Ví dụ, nhận hai sự kiện **cancel** cho cùng một đăng ký:

- Có thể lần đầu chuyển **CONFIRMED** sang **CANCELLED**, lần thứ hai trả kết quả đã hủy mà không giải phóng thêm chỗ.
- Hoặc hợp đồng có thể quy định lần thứ hai bị từ chối vì trạng thái đã thay đổi.

Cả hai cách có thể hợp lệ nếu được đặc tả. Điều không được phép là giải phóng hai chỗ hoặc phát hai side effect nghiệp vụ ngoài ý muốn.

### 6.5. Kiểm tra sự kiện đến trễ hoặc sai thứ tự

Ví dụ, sự kiện **paymentSucceeded** đến sau khi đơn đã bị hủy. Hệ thống cần có quy tắc về việc từ chối, hoàn tiền, đưa vào xử lý ngoại lệ hoặc yêu cầu đối soát. Không nên để trạng thái đơn hàng quay lại **CONFIRMED** một cách vô điều kiện.

Test nên tạo thứ tự sự kiện khác nhau, ghi timestamp/sequence ID và xác minh trạng thái cuối cùng theo chính sách.

## 7. Kỹ thuật thiết kế kiểm thử dựa trên trạng thái

Có nhiều mức bao phủ cho state model. Mức cần chọn phụ thuộc độ phức tạp, rủi ro và chi phí.

### 7.1. State coverage – bao phủ trạng thái

Đảm bảo mỗi trạng thái được đi tới ít nhất một lần trong quá trình kiểm thử.

Ví dụ, suite cần có đường đi để đạt **DRAFT**, **SUBMITTED**, **CONFIRMED**, **REJECTED**, **CANCELLED** và **COMPLETED**.

State coverage hữu ích để phát hiện trạng thái không thể đạt tới hoặc giao diện xử lý một trạng thái chưa được kiểm tra. Tuy nhiên, nó không đảm bảo mọi chuyển đổi giữa các trạng thái đã được kiểm tra.

### 7.2. Transition coverage – bao phủ chuyển đổi

Đảm bảo mỗi chuyển đổi được mô hình hóa được thực hiện ít nhất một lần. Mức này kiểm tra cả sự kiện, guard và trạng thái đích.

Một trạng thái có thể được đi tới bằng nhiều chuyển đổi khác nhau. Chỉ đạt state coverage có thể bỏ sót một đường vào trạng thái đó. Transition coverage giúp phát hiện thiếu sót này.

### 7.3. Transition-pair coverage – bao phủ cặp chuyển đổi liên tiếp

Đảm bảo các cặp chuyển đổi liên tiếp quan trọng được kiểm tra. Một chuyển đổi có thể đúng khi chạy riêng nhưng gây lỗi cho chuyển đổi tiếp theo do trạng thái hoặc action trước đó.

Ví dụ:

- **SUBMITTED → CONFIRMED → CANCELLED**.
- **SUBMITTED → REJECTED**, sau đó thử gửi lại.
- **CONFIRMED → COMPLETED**, sau đó thử hủy.

Mức này hữu ích cho các workflow có phụ thuộc giữa các bước.

### 7.4. Transition-sequence coverage – bao phủ chuỗi chuyển đổi

Kiểm tra các chuỗi dài hơn, gồm nhiều sự kiện và trạng thái. Không phải lúc nào cũng có thể bao phủ mọi chuỗi vì số đường đi có thể tăng theo cấp số nhân hoặc có vòng lặp. Nhóm cần giới hạn độ dài, ưu tiên chuỗi rủi ro cao và xác định điều kiện dừng.

Ví dụ chuỗi:

~~~text
DRAFT -> SUBMITTED -> CONFIRMED -> CANCELLED
~~~

Chuỗi khác:

~~~text
DRAFT -> SUBMITTED -> REJECTED
~~~

Sau chuỗi thứ hai, thử gửi sự kiện **complete** hoặc **cancel** để xác minh hành vi bị cấm theo mô hình.

### 7.5. Invalid-transition coverage – bao phủ chuyển đổi không hợp lệ

Chọn các sự kiện bị cấm có ý nghĩa và xác minh hệ thống từ chối an toàn. Không nhất thiết phải thử mọi sự kiện sai trên mọi trạng thái nếu số tổ hợp quá lớn; ưu tiên theo rủi ro.

Ví dụ:

- **DRAFT → complete** bị cấm.
- **REJECTED → complete** bị cấm.
- **CANCELLED → CONFIRMED** bị cấm nếu không có quy trình mở lại.
- **COMPLETED → cancel** bị cấm nếu chính sách không cho hủy sau hoàn tất.

### 7.6. So sánh các mức bao phủ

| Mức bao phủ | Điều cần đạt | Giới hạn |
| --- | --- | --- |
| State coverage | Đã đi qua từng trạng thái. | Có thể bỏ sót chuyển đổi. |
| Transition coverage | Đã thực hiện từng chuyển đổi được mô hình hóa. | Không bao phủ mọi cặp hoặc chuỗi. |
| Transition-pair coverage | Đã kiểm tra các cặp chuyển đổi liên tiếp được chọn. | Chuỗi dài hơn vẫn có thể bị bỏ sót. |
| Transition-sequence coverage | Đã kiểm tra các chuỗi theo độ dài/phạm vi đã chọn. | Không thực tế nếu đòi mọi chuỗi vô hạn. |
| Invalid-transition coverage | Đã kiểm tra các sự kiện bị cấm quan trọng. | Cần chọn theo rủi ro, không thể thử mọi tổ hợp tùy ý. |

Tên gọi và định nghĩa chi tiết có thể khác theo phương pháp hoặc công cụ. Báo cáo cần ghi rõ tiêu chí bao phủ thực tế thay vì chỉ nêu một phần trăm không có định nghĩa.

## 8. Thiết kế test case cho chuyển đổi trạng thái

Một test case dựa trên trạng thái cần xác định trạng thái ban đầu, sự kiện, guard, trạng thái mong đợi và action cần kiểm tra.

### 8.1. Cấu trúc ca kiểm thử

| Thành phần | Câu hỏi |
| --- | --- |
| Đối tượng và trạng thái ban đầu | Đang kiểm tra đối tượng nào và nó đang ở trạng thái gì? |
| Sự kiện | Sự kiện hoặc thao tác nào được gửi? |
| Guard | Điều kiện nào đúng/sai tại thời điểm gửi? |
| Trạng thái mong đợi | Trạng thái có chuyển đổi không? Nếu có, sang đâu? |
| Action mong đợi | Dữ liệu, tài nguyên, thông báo hoặc lịch sử nào thay đổi? |
| Bất biến | Quy tắc nào phải tiếp tục đúng? |
| Bằng chứng | Cần quan sát response, database, log, event hay giao diện nào? |
| Dọn dẹp | Làm sao khôi phục trạng thái mà không mất bằng chứng? |

### 8.2. Ví dụ: chuyển đổi được phép

**ID:** ST-ENR-001  
**Mục tiêu:** xác nhận yêu cầu đủ điều kiện có thể được duyệt.

**Tiền điều kiện:**

- Yêu cầu ở trạng thái **SUBMITTED**.
- Học viên đang hoạt động và đủ tiên quyết.
- Khóa học còn chỗ.
- Người duyệt có quyền và không vi phạm quy tắc phân tách nhiệm vụ.

**Thao tác:** người duyệt gửi sự kiện **approve**.

**Kết quả mong đợi:**

- Trạng thái chuyển sang **CONFIRMED**.
- Một chỗ được giữ đúng một lần.
- Người duyệt và thời điểm được ghi vào lịch sử.
- Sự kiện xác nhận được phát theo hợp đồng.
- Không tạo đăng ký trùng.

### 8.3. Ví dụ: chuyển đổi bị cấm

**ID:** ST-ENR-002  
**Mục tiêu:** không cho phép hoàn tất một yêu cầu chưa được xác nhận.

**Tiền điều kiện:**

- Yêu cầu ở trạng thái **DRAFT**.
- Không có bản ghi xác nhận hoặc reservation.

**Thao tác:** gửi sự kiện **complete**.

**Kết quả mong đợi:**

- Hệ thống từ chối theo hợp đồng.
- Trạng thái vẫn là **DRAFT**.
- Không tạo kết quả hoàn thành.
- Không phát sự kiện hoàn thành.
- Không thay đổi số chỗ hoặc dữ liệu liên quan.

### 8.4. Ví dụ: guard không thỏa

**ID:** ST-ENR-003  
**Mục tiêu:** không duyệt khi khóa học hết chỗ.

**Tiền điều kiện:** yêu cầu **SUBMITTED**, học viên đủ tiên quyết, khóa học còn 0 chỗ.

**Thao tác:** gửi **approve**.

**Kết quả mong đợi:** yêu cầu không chuyển sang **CONFIRMED**; hệ thống trả kết quả theo chính sách hết chỗ; không tạo reservation; không phát sự kiện xác nhận.

### 8.5. Ví dụ: sự kiện lặp

**ID:** ST-ENR-004  
**Mục tiêu:** xử lý sự kiện **cancel** lặp mà không giải phóng chỗ hai lần.

**Tiền điều kiện:** đăng ký ở **CONFIRMED**, đang giữ một chỗ.

**Thao tác:** gửi **cancel** hai lần với cùng định danh thao tác logic.

**Kết quả mong đợi:** trạng thái cuối là **CANCELLED**; số chỗ được giải phóng đúng một lần; lịch sử và response phù hợp với hợp đồng idempotency.

## 9. Kiểm thử chuỗi thao tác và đường đi trạng thái

Một số defect chỉ xuất hiện sau một chuỗi sự kiện. Vì vậy, test cần kiểm tra không chỉ từng chuyển đổi riêng lẻ mà còn cả các đường đi có ý nghĩa.

### 9.1. Chọn đường đi đại diện

Đường đi nên bao phủ:

- Đường đi thành công phổ biến.
- Nhánh từ chối hoặc ngoại lệ.
- Trạng thái kết thúc.
- Các chuyển đổi có action quan trọng.
- Các chuyển đổi lặp hoặc có thể đảo ngược.
- Các chuỗi liên quan tới quyền và thời hạn.

Ví dụ với yêu cầu phê duyệt:

~~~text
Đường đi A: DRAFT -> SUBMITTED -> CONFIRMED -> COMPLETED
Đường đi B: DRAFT -> SUBMITTED -> REJECTED
Đường đi C: DRAFT -> SUBMITTED -> CANCELLED
Đường đi D: DRAFT -> SUBMITTED -> CONFIRMED -> CANCELLED
~~~

Sau mỗi đường đi, cần kiểm tra trạng thái cuối, action, lịch sử và bất biến.

### 9.2. Kiểm tra chuyển đổi quay lại hoặc mở lại

Một số hệ thống cho phép chuyển trạng thái quay lại hoặc mở lại. Ví dụ, yêu cầu bị trả về để bổ sung có thể chuyển từ **SUBMITTED** sang **NEEDS_INFO**, sau đó người tạo cập nhật và gửi lại.

Không nên mặc định đây là chuyển đổi ngược đơn giản. Cần xác định:

- Ai có quyền yêu cầu bổ sung?
- Dữ liệu nào được sửa?
- Lịch sử phê duyệt trước đó được giữ thế nào?
- Thời hạn có được tính lại không?
- Các action cũ có bị lặp khi gửi lại không?

### 9.3. Kiểm tra vòng lặp

Vòng lặp có thể xuất hiện trong workflow, ví dụ yêu cầu được trả về nhiều lần để bổ sung. Kiểm thử cần giới hạn số vòng, xác định điều kiện kết thúc và kiểm tra không có vòng lặp vô hạn hoặc side effect lặp.

### 9.4. Kiểm tra đường đi không thể đạt tới

Một trạng thái không thể đạt tới có thể là trạng thái thừa hoặc là dấu hiệu thiếu sự kiện/guard. Review mô hình để xác định:

- Trạng thái có đường vào hợp lệ không?
- Có trạng thái nào chỉ có thể đạt bằng một chuỗi không thể xảy ra không?
- Có chuyển đổi nào không bao giờ được thực thi do guard mâu thuẫn?
- Có trạng thái kết thúc nhưng vẫn có sự kiện làm thay đổi nó không?

Các phát hiện này giúp cải thiện cả yêu cầu và thiết kế, không chỉ test case.

## 10. Kiểm tra action và bất biến sau chuyển đổi

Chỉ xác nhận nhãn trạng thái thay đổi là chưa đủ. Mỗi chuyển đổi có thể kéo theo nhiều tác động và các quy tắc cần duy trì.

### 10.1. Kiểm tra side effect

Ví dụ khi đơn hàng chuyển sang **CONFIRMED**:

- Hàng tồn được giữ hoặc giảm theo thiết kế.
- Giao dịch thanh toán được liên kết đúng.
- Lịch sử trạng thái có người thực hiện và thời gian.
- Sự kiện xác nhận được phát đúng một lần về mặt tác động nghiệp vụ.
- Thông báo được gửi theo chính sách.

Nếu một action thất bại, cần xác định hệ thống rollback toàn bộ, dùng transaction, outbox, saga hay cơ chế bù trừ. Test phải dựa trên thiết kế đã xác nhận.

### 10.2. Bất biến cần kiểm tra

Một số bất biến có thể áp dụng sau mỗi chuyển đổi:

- Không có hai trạng thái loại trừ lẫn nhau cùng đúng tại một thời điểm.
- Không có đăng ký xác nhận vượt sức chứa.
- Không có đơn đã hủy nhưng vẫn giữ tồn kho nếu chính sách yêu cầu giải phóng.
- Một thao tác logic không tạo side effect trùng khi được gửi lại.
- Trạng thái kết thúc không tự quay về trạng thái hoạt động nếu không có chuyển đổi được cho phép.
- Mọi chuyển đổi quan trọng có bản ghi audit theo yêu cầu.

### 10.3. Kiểm tra tính nguyên tử và phục hồi

Nếu chuyển đổi gồm nhiều action, lỗi giữa chừng có thể tạo trạng thái không nhất quán. Ví dụ, đơn chuyển sang **PAID** nhưng ghi nhận thanh toán thất bại; hoặc trạng thái đăng ký chuyển sang **CANCELLED** nhưng chỗ không được giải phóng.

Hãy tạo lỗi có kiểm soát tại từng điểm quan trọng và xác minh:

- Trạng thái cuối theo chính sách.
- Action đã hoàn thành hoặc được bù trừ.
- Không có side effect không thể giải thích.
- Có thể retry an toàn hoặc đưa vào quy trình đối soát.
- Log và lịch sử đủ để điều tra.

## 11. Quyền, thời gian và đồng thời trong mô hình trạng thái

Trạng thái hiện tại không phải yếu tố duy nhất quyết định chuyển đổi. Một chuyển đổi có thể phụ thuộc người thực hiện, thời gian hoặc sự kiện đồng thời.

### 11.1. Quyền của tác nhân

Hai người dùng nhìn cùng một đối tượng ở cùng trạng thái nhưng có thể có quyền khác nhau. Ví dụ, người tạo được rút yêu cầu khi **SUBMITTED**, người duyệt được approve hoặc reject, còn người không liên quan không được thay đổi.

Test cần kết hợp:

- Trạng thái hiện tại.
- Sự kiện.
- Vai trò và phạm vi quyền.
- Chủ sở hữu đối tượng.
- Guard nghiệp vụ.

Thử cả chuyển đổi đúng quyền và chuyển đổi bị cấm do thiếu quyền. Kiểm tra cả API và giao diện nếu hai bề mặt có thể xử lý khác nhau.

### 11.2. Điều kiện thời gian

Một chuyển đổi có thể chỉ được phép trong khoảng thời gian. Ví dụ, hủy đăng ký trước hạn; phê duyệt trước thời điểm hết hiệu lực; tự động chuyển sang **EXPIRED** khi hết thời gian.

Kiểm tra:

- Ngay trước thời hạn.
- Đúng thời điểm ranh giới.
- Ngay sau thời hạn.
- Múi giờ và nguồn đồng hồ.
- Sự kiện timeout đến trễ hoặc được xử lý nhiều lần.

Kết quả mong đợi phải dựa trên định nghĩa chính xác về khoảng thời gian, chẳng hạn đầu mút có bao gồm hay không.

### 11.3. Hai sự kiện xảy ra gần như đồng thời

Ví dụ, người dùng hủy đơn trong khi hệ thống nhận xác nhận thanh toán. Cả hai sự kiện có thể cạnh tranh để thay đổi cùng trạng thái.

Nhóm cần xác định:

- Thứ tự nào được hệ thống xem là hợp lệ?
- Có cơ chế version, optimistic lock hoặc transaction không?
- Nếu một sự kiện thắng, sự kiện còn lại bị từ chối hay được xử lý bù trừ?
- Trạng thái cuối và các action có nhất quán không?

Test nên tạo đồng thời có kiểm soát, lưu timestamp, version và trace. Không nên giả định thứ tự thực thi từ thời điểm gửi request phía client.

## 12. Mô hình trạng thái phân cấp và trạng thái kết hợp

Một hệ thống phức tạp có thể có nhiều trạng thái con hoặc nhiều vùng trạng thái chạy song song. Nếu biểu diễn tất cả tổ hợp thành trạng thái phẳng, mô hình có thể phình to.

### 12.1. Trạng thái phân cấp

Ví dụ, đơn hàng có trạng thái tổng thể **ACTIVE**, bên trong có các trạng thái con:

- **UNPAID**.
- **PAID**.
- **FULFILLING**.

Sau đó đơn có thể chuyển sang **CLOSED**. Mô hình phân cấp cho phép nhóm chung các quy tắc áp dụng cho trạng thái con thuộc **ACTIVE**, đồng thời mô tả chi tiết các chuyển đổi bên trong.

### 12.2. Nhiều vùng trạng thái song song

Một đơn hàng có thể đồng thời có trạng thái thanh toán và trạng thái giao hàng:

- Thanh toán: **PENDING**, **PAID**, **REFUNDED**.
- Giao hàng: **NOT_READY**, **PACKING**, **SHIPPED**, **DELIVERED**.

Không nên gộp tất cả tổ hợp thành một danh sách dài như **PAID_PACKING**, **PAID_SHIPPED**, **REFUNDED_DELIVERED** nếu hai vòng đời độc lập. Thay vào đó, mô hình hóa riêng từng vùng và định nghĩa các bất biến liên kết giữa chúng. Ví dụ, chỉ được giao hàng khi thanh toán đã được xác nhận hoặc có chính sách cho phép giao trước.

### 12.3. Tránh mô hình hóa quá mức

Mô hình trạng thái phục vụ kiểm thử, không cần mô phỏng mọi chi tiết nội bộ. Nếu trạng thái không ảnh hưởng hành vi, quyền, dữ liệu hoặc rủi ro cần kiểm tra, có thể không cần đưa vào mô hình. Ngược lại, không được gộp hai trạng thái có quy tắc chuyển đổi khác nhau chỉ để sơ đồ ngắn hơn.

## 13. Tự động hóa kiểm thử trạng thái

Mô hình trạng thái có thể được chuyển thành test tự động bằng cách định nghĩa tập trạng thái, sự kiện, guard và action mong đợi. Test runner có thể tạo đường đi, thực hiện sự kiện và kiểm tra trạng thái sau mỗi bước.

### 13.1. Pseudocode cho state transition test

~~~python
def test_approval_transition(model, system):
    request = system.create_request(state="SUBMITTED")
    model.state = "SUBMITTED"

    result = system.send_event(request.id, "approve", actor="authorized_approver")
    model.apply("approve", guard=True)

    assert result.accepted is True
    assert system.get_state(request.id) == model.state
    assert system.reserved_capacity(request.course_id) == 1
    assert system.has_approval_audit(request.id)
~~~

Đây là pseudocode minh họa. Model tham chiếu cần độc lập với logic sản phẩm ở mức đủ để tránh lặp lại cùng lỗi. Trong test thực tế, cần bổ sung dữ liệu, cleanup, xác minh side effect và xử lý trạng thái bất đồng bộ.

### 13.2. Sinh chuỗi sự kiện

Có thể sinh chuỗi như:

~~~text
submit -> approve -> cancel
submit -> reject -> complete
submit -> withdraw -> approve
submit -> approve -> approve
~~~

Chuỗi thứ ba kiểm tra sự kiện approve đến sau khi yêu cầu đã bị rút. Chuỗi thứ tư kiểm tra approve lặp. Mỗi bước cần xác định guard, kết quả và bất biến.

Không nên sinh mọi chuỗi sự kiện tùy ý nếu phần lớn không có ý nghĩa. Hãy dùng model để sinh cả chuỗi hợp lệ và một số chuỗi cố ý vi phạm, sau đó xác minh hệ thống xử lý đúng.

### 13.3. Dùng model làm oracle

Model có thể dự đoán trạng thái kỳ vọng sau mỗi sự kiện. Tuy nhiên, model phải được xây dựng từ yêu cầu đã xác nhận và review độc lập. Nếu model sao chép chính implementation, hai bên có thể cùng sai.

Với action bên ngoài như gửi email hoặc thanh toán, model có thể chỉ kiểm tra sự kiện được tạo hoặc giao dịch được ghi nhận theo hợp đồng; không nhất thiết phải phụ thuộc vào nhà cung cấp thật trong mọi lần chạy.

### 13.4. Thu nhỏ chuỗi gây lỗi

Nếu một chuỗi dài gây chuyển đổi sai, có thể giảm số sự kiện để tìm chuỗi tối thiểu. Ví dụ, chuỗi 20 thao tác có thể thu nhỏ thành **submit → cancel → approve** và vẫn khiến yêu cầu bị xác nhận sau khi hủy. Chuỗi tối thiểu giúp viết regression test dễ đọc.

## 14. Đánh giá bao phủ và rủi ro của mô hình

Không phải mọi trạng thái và chuyển đổi đều có mức quan trọng như nhau. Một lỗi ở trạng thái thanh toán hoặc phân quyền có thể nghiêm trọng hơn lỗi ở trạng thái hiển thị phụ.

### 14.1. Bao phủ theo trạng thái và chuyển đổi

Có thể báo cáo:

- Số trạng thái trong mô hình và số trạng thái đã được đi tới.
- Số chuyển đổi hợp lệ và số chuyển đổi đã được kiểm tra.
- Số chuyển đổi bị cấm quan trọng đã được thử.
- Các cặp hoặc chuỗi chuyển đổi đã bao phủ.
- Các guard đã kiểm tra ở cả nhánh đúng và sai.
- Các action và bất biến đã có bằng chứng.

Ví dụ, nếu mô hình có 6 trạng thái và 8 chuyển đổi hợp lệ, báo cáo có thể ghi 6/6 trạng thái đã được đi tới, 7/8 chuyển đổi hợp lệ đã được kiểm tra và 5 chuyển đổi bị cấm có rủi ro cao đã được thử. Cần nêu rõ danh sách còn thiếu và lý do.

### 14.2. Ưu tiên theo rủi ro

Ưu tiên các chuyển đổi liên quan đến:

- Tiền, thanh toán, hoàn tiền và giao dịch.
- Quyền truy cập và dữ liệu cá nhân.
- Cấp phát hoặc giải phóng tài nguyên có giới hạn.
- Trạng thái không thể hoàn tác hoặc khó khôi phục.
- Sự kiện bất đồng bộ, retry và xử lý trùng.
- Thời hạn, hết hạn và tự động chuyển trạng thái.
- Nhiều tác nhân hoặc thao tác đồng thời.

Một mô hình nhỏ nhưng kiểm tra sâu các chuyển đổi rủi ro cao có thể hữu ích hơn việc chạy qua mọi trạng thái ít quan trọng mà không xác minh action.

### 14.3. Ghi nhận giới hạn

Nếu chưa kiểm tra được một chuyển đổi do môi trường hoặc phụ thuộc không sẵn sàng, hãy ghi rõ. Nếu một action được thay bằng stub, báo cáo cần nêu phần tích hợp thật chưa được xác minh. Không tuyên bố mô hình đã được bao phủ đầy đủ chỉ dựa trên số trạng thái đã đi tới.

## 15. Những sai lầm thường gặp

- **Nhầm sự kiện với trạng thái:** đặt tên **APPROVE** cho trạng thái thay vì **APPROVED** hoặc không phân biệt thao tác với kết quả.
- **Bỏ qua guard:** kiểm tra trạng thái nguồn và đích nhưng không thử điều kiện cho phép.
- **Chỉ kiểm tra đường đi hợp lệ:** không thử sự kiện bị cấm hoặc sự kiện đến sai trạng thái.
- **Chỉ kiểm tra trạng thái cuối:** bỏ qua action, lịch sử và side effect giữa các bước.
- **Gộp nhiều đối tượng có vòng đời riêng:** làm mô hình khó hiểu và che khuất trạng thái độc lập.
- **Không xác định trạng thái kết thúc:** cho phép thao tác không hợp lệ sau khi quy trình hoàn tất.
- **Không kiểm tra sự kiện lặp:** tạo giao dịch, thông báo hoặc giải phóng tài nguyên nhiều lần.
- **Bỏ qua sự kiện đến trễ:** trạng thái có thể bị lùi hoặc ghi đè ngoài ý muốn.
- **Không kiểm thử đồng thời:** bỏ sót race condition giữa hai chuyển đổi.
- **Mô hình quá chi tiết:** số trạng thái tăng mạnh nhưng không làm rõ thêm hành vi cần kiểm tra.
- **Mô hình thiếu căn cứ:** tự suy diễn quy tắc mà nghiệp vụ chưa xác nhận.
- **Chỉ đo state coverage:** đi qua mọi trạng thái nhưng bỏ sót chuyển đổi hoặc guard quan trọng.

## 16. Checklist thiết kế kiểm thử theo mô hình trạng thái

### Mô hình

- [ ] Đối tượng có vòng đời đã được xác định rõ.
- [ ] Tập trạng thái có ý nghĩa và không trùng lặp.
- [ ] Trạng thái đầu và trạng thái kết thúc được xác định.
- [ ] Sự kiện, guard và action được mô tả rõ.
- [ ] Chuyển đổi được phép và bị cấm có căn cứ từ yêu cầu.
- [ ] Các trạng thái phân cấp hoặc song song được mô hình hóa khi cần.

### Thiết kế test

- [ ] Có test cho chuyển đổi hợp lệ và guard đúng.
- [ ] Có test cho chuyển đổi bị cấm và guard sai.
- [ ] Có test cho sự kiện lặp, đến trễ hoặc sai thứ tự.
- [ ] Có test cho chuỗi chuyển đổi quan trọng và trạng thái kết thúc.
- [ ] Có test cho quyền, thời gian và đồng thời nếu liên quan.
- [ ] Action, side effect và bất biến sau chuyển đổi được xác minh.
- [ ] State coverage và transition coverage được đánh giá theo rủi ro.

### Thực thi và bằng chứng

- [ ] Tiền điều kiện và trạng thái ban đầu có thể tái lập.
- [ ] Mỗi test có kết quả mong đợi và oracle rõ.
- [ ] Trạng thái sau từng bước quan trọng được quan sát.
- [ ] Lịch sử, log, event và dữ liệu được lưu khi cần.
- [ ] Cleanup không làm mất bằng chứng của failure.
- [ ] Model tham chiếu độc lập và được review.
- [ ] Các chuyển đổi chưa kiểm tra và rủi ro tồn dư được báo cáo.

## Kết luận

Mô hình trạng thái mô tả những tình trạng hợp lệ của một đối tượng và các sự kiện có thể làm nó chuyển đổi. Khi thiết kế kiểm thử, cần xác định trạng thái, sự kiện, guard, action, trạng thái đầu/cuối và cả những chuyển đổi bị cấm. Kiểm tra không chỉ dừng ở trạng thái đích mà còn phải xác minh dữ liệu, lịch sử, side effect và bất biến. State coverage, transition coverage và kiểm thử chuỗi giúp đánh giá phạm vi theo nhiều mức; các trường hợp sự kiện lặp, đến trễ, sai thứ tự, sai quyền hoặc đồng thời giúp phát hiện lỗi khó thấy. Một mô hình có căn cứ và được chọn theo rủi ro giúp biến vòng đời nghiệp vụ thành các ca kiểm thử rõ ràng, có thể tái lập và có bằng chứng.
