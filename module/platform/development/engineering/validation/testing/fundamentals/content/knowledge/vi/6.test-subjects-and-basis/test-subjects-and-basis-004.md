# Phân biệt điều kiện kiểm thử, ca kiểm thử và thủ tục kiểm thử

Một yêu cầu phần mềm có thể ngắn gọn: “Không cho phép đăng ký khi lớp học đã đủ chỗ”. Tuy nhiên, để kiểm tra nó một cách có căn cứ, nhóm cần trả lời những câu hỏi khác nhau: **Cụ thể hành vi hoặc thuộc tính nào phải được kiểm tra?** **Dữ liệu, tình huống và kết quả kỳ vọng nào đủ để kết luận?** **Khi thực thi, phải chuẩn bị môi trường, chạy bước nào trước và thu bằng chứng ở đâu?** Ba câu hỏi tương ứng với ba khái niệm gần nhau nhưng không đồng nghĩa: **điều kiện kiểm thử (test condition)**, **ca kiểm thử (test case)** và **thủ tục kiểm thử (test procedure)**.

Trong chương **Đối tượng và căn cứ** của module **VALIDATION_TESTING_FUNDAMENTALS**, bài này giúp người học xây dựng một chuỗi truy vết từ yêu cầu và rủi ro đến phép kiểm chứng có thể thực thi, lặp lại và đánh giá. Kỹ năng này kết nối với những phần nền tảng khác của kiểm thử phần mềm: phân biệt error–defect–failure, verification–validation, cấp độ và loại kiểm thử, lựa chọn dữ liệu/môi trường, kiểm thử thủ công/tự động, ghi nhận lỗi và xác định bao phủ dựa trên rủi ro.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa và **phân biệt đúng mục đích** của test basis, test item, test condition, test case, test procedure và test execution result.
2. Biến một yêu cầu hoặc rủi ro thành **điều kiện kiểm thử** có thể truy vết, rồi chọn những **ca kiểm thử cụ thể** có tiền điều kiện, đầu vào, hành động và kết quả kỳ vọng.
3. Tổ chức **thủ tục kiểm thử** bao gồm trình tự chạy, setup, quản lý dữ liệu, đồng bộ, thu bằng chứng và teardown.
4. Phân biệt **điều kiện kiểm thử** với **tiền điều kiện của một ca kiểm thử**, phân biệt **thủ tục** với **test script**, cũng như phân biệt **kết quả kỳ vọng** với **kết quả thực tế**.
5. Thiết kế bảng truy vết yêu cầu → điều kiện → ca kiểm thử → thủ tục → kết quả thực thi và giải thích các quan hệ một–nhiều, nhiều–nhiều.
6. Áp dụng mô hình cho kiểm thử API, giao diện, thủ công và tự động, đồng thời quyết định độ sâu theo **khả năng xảy ra và mức độ tác động của rủi ro**.

## 1. Khung khái niệm: từ căn cứ đến bằng chứng

Một phép kiểm thử đáng tin bắt đầu từ **căn cứ kiểm thử (test basis)**: thông tin làm cơ sở xác định hệ thống nên có hành vi nào, ở phạm vi nào. Căn cứ có thể là đặc tả yêu cầu, user story và acceptance criteria, quy tắc nghiệp vụ đã phê duyệt, hợp đồng API, thiết kế, tiêu chuẩn áp dụng hoặc mục tiêu sử dụng đã được thống nhất.

Từ căn cứ, nhóm xác định **đối tượng kiểm thử (test item)**: thành phần hoặc sản phẩm cụ thể cần kiểm tra, chẳng hạn API đăng ký lớp học, mô-đun tính học phí hay toàn bộ luồng nộp bài. Sau đó mới phân rã thành những điều kiện và ca kiểm thử.

| Khái niệm | Câu hỏi chính | Đầu ra cần có | Ví dụ ngắn |
| --- | --- | --- | --- |
| **Test basis – căn cứ kiểm thử** | Chuẩn nào cho biết hệ thống phải đáp ứng điều gì? | Quy tắc/tiêu chí có phiên bản và nguồn tin cậy | “Lớp tối đa 30 học viên đã xác nhận” |
| **Test item – đối tượng kiểm thử** | Phần nào của hệ thống đang được đánh giá? | Phạm vi và ranh giới của sản phẩm/thành phần | API đăng ký lớp và dữ liệu đăng ký |
| **Test condition – điều kiện kiểm thử** | Khía cạnh/hành vi/thuộc tính nào **cần được kiểm tra**? | Mục tiêu kiểm chứng có thể truy vết | Không xác nhận vượt sức chứa 30 chỗ |
| **Test case – ca kiểm thử** | Với trạng thái và dữ liệu cụ thể, làm gì và mong đợi kết quả nào? | Tiền điều kiện, đầu vào, hành động, kỳ vọng và hậu điều kiện cần kiểm tra | Đã có 30 người; thêm một người → bị từ chối |
| **Test procedure – thủ tục kiểm thử** | Chuẩn bị, chạy và thu chứng cứ theo **trình tự nào**? | Các bước setup, thứ tự chạy ca, cách quan sát và dọn dẹp | Tạo lớp, seed 30 đăng ký, chạy TC-02, truy vấn trạng thái, xóa fixture |
| **Test execution result – kết quả thực thi** | Thực tế đã xảy ra gì trên bản build/môi trường nào? | Actual, bằng chứng, PASS/FAIL/BLOCKED/INCONCLUSIVE | API từ chối đúng, số người vẫn là 30 → PASS |

Sơ đồ khái quát:

~~~mermaid
flowchart TD
    A["Căn cứ kiểm thử / rủi ro"] --> B["Điều kiện kiểm thử: điều gì cần kiểm?"]
    B --> C["Ca kiểm thử: dữ liệu và kỳ vọng cụ thể"]
    C --> D["Thủ tục kiểm thử: setup, thứ tự, quan sát"]
    D --> E["Lần chạy: actual và bằng chứng"]
    E --> F["Kết luận, defect, rủi ro còn lại"]
    A --> G["Đối tượng kiểm thử: phạm vi áp dụng"]
    G --> B
~~~

Sơ đồ thể hiện cách tư duy, **không bắt buộc một điều kiện chỉ sinh đúng một ca**, cũng không bắt buộc một thủ tục chỉ chạy một ca. Khi yêu cầu thay đổi, có thể phải điều chỉnh nhiều điều kiện, ca và thủ tục liên quan.

### 1.1. Cách nhớ nhanh bằng ba câu

**Test condition:** “Điều gì cần được kiểm chứng?”  
**Test case:** “Với ví dụ cụ thể nào và tiêu chí đúng/sai ra sao?”  
**Test procedure:** “Làm thế nào để thực thi, lặp lại và ghi nhận những ví dụ ấy?”

Hãy hình dung kiểm tra một cây cầu:

- **Điều kiện:** khả năng chịu tải trong giới hạn thiết kế.
- **Ca:** tải trọng cụ thể X trong điều kiện Y, độ biến dạng không vượt ngưỡng Z.
- **Thủ tục:** đặt dụng cụ đo, hiệu chuẩn, tăng tải theo trình tự cho phép, ghi số liệu, tháo tải và khôi phục trạng thái.

Phép so sánh chỉ giúp ghi nhớ cấu trúc: trong phần mềm, việc chạy test phụ thuộc nhiều vào dữ liệu, trạng thái, phiên bản và các dịch vụ liên quan.

## 2. Điều kiện kiểm thử: xác định khía cạnh cần đánh giá

**Điều kiện kiểm thử (test condition)** là một khía cạnh của căn cứ kiểm thử có liên quan đến mục tiêu kiểm thử và cần được kiểm tra. Nó có thể là quy tắc, tính chất, luồng, trạng thái, giao dịch, yêu cầu chất lượng hoặc một nguy cơ mà nhóm cần bằng chứng để đánh giá.

Ví dụ với một nền tảng học tập, những điều kiện kiểm thử ở mức khái quát:

- **CT-REG-01:** Không tạo đăng ký đã xác nhận vượt giới hạn chỗ của lớp.
- **CT-REG-02:** Chỉ tài khoản đủ điều kiện mới được tạo đăng ký.
- **CT-REG-03:** Gửi lại cùng yêu cầu theo cơ chế idempotency đã được thống nhất không tạo bản ghi trùng.
- **CT-REG-04:** API từ chối truy cập trái phép vào dữ liệu đăng ký.
- **CT-REG-05:** Trạng thái thông báo đăng ký khớp với dữ liệu đã lưu.

Một điều kiện như CT-REG-01 **chưa phải một ca kiểm thử hoàn chỉnh**: chưa nêu lớp đang có bao nhiêu học viên, tài khoản nào thao tác, đầu vào nào, phản hồi cụ thể, điểm quan sát và hậu điều kiện.

### 2.1. Mức trừu tượng của điều kiện

Điều kiện có thể được mô tả từ tổng quát đến chi tiết theo mức rủi ro:

| Độ chi tiết | Ví dụ điều kiện | Nhận xét |
| --- | --- | --- |
| Quá rộng | “Kiểm tra đăng ký khóa học” | Không xác định hành vi nào cần chứng minh |
| Có ý nghĩa | “Không cho phép số đăng ký đã xác nhận vượt sức chứa lớp” | Có thể truy vết tới quy tắc nghiệp vụ |
| Chi tiết theo rủi ro | “Giữ bất biến sức chứa khi hai yêu cầu tranh chỗ cuối đồng thời” | Nhắm tới lỗi cạnh tranh có tác động rõ |
| Lẫn sang ca cụ thể | “Có 30 học viên rồi, A bấm đăng ký, nhận HTTP 409” | Gần như đã có điều kiện đầu vào và oracle của test case |

Điều kiện nên đủ cụ thể để nhóm **lập kế hoạch và quyết định cần bằng chứng gì**. Không cần cố ép mọi dự án dùng cùng độ hạt. Với luồng ít rủi ro, có thể nhóm một số hành vi; với tiền, quyền, dữ liệu hoặc trạng thái đồng thời, nên tách điều kiện để quản lý rủi ro rõ ràng.

### 2.2. Nguồn hình thành test condition

Điều kiện kiểm thử không chỉ sinh từ chức năng có nút bấm:

| Nguồn | Câu hỏi khai thác | Điều kiện kiểm thử ví dụ |
| --- | --- | --- |
| **Yêu cầu chức năng** | Quy tắc nào phải được thỏa? | Đăng ký không vượt 30 người |
| **Hợp đồng API** | Input/output/trạng thái/hợp đồng lỗi nào cần giữ? | Khi đủ chỗ, phản hồi theo mã trạng thái quy định |
| **Mô hình dữ liệu và thiết kế** | Bất biến và tương tác nào có thể sai? | Hai yêu cầu song song không làm dữ liệu vượt sức chứa |
| **Yêu cầu phi chức năng** | Tốc độ, độ sẵn sàng, bảo mật, tiếp cận phải đạt gì? | Thời gian phản hồi dưới ngưỡng trong tải đã chốt |
| **Mục đích sử dụng** | Người dùng phải thực hiện được nhiệm vụ gì? | Học viên nhận biết chính xác đã được xác nhận hay còn chờ |
| **Rủi ro sản phẩm** | Failure nào có hậu quả lớn và dễ xảy ra? | Không lộ đăng ký của tài khoản khác |
| **Lịch sử defect/incident** | Tình huống nào từng sai? | Retry không sinh đăng ký trùng sau timeout |

Nếu căn cứ chưa nói rõ xử lý tài khoản đã vô hiệu hóa hoặc đăng ký đang chờ duyệt, điều kiện kiểm thử có thể ghi **“cần xác định quy tắc”** trước khi sinh ca có expected cụ thể. Không tự bịa oracle rồi coi behavior khác là defect.

### 2.3. Phân biệt test condition và precondition

Hai từ đều có chữ “điều kiện” nhưng khác chức năng:

| | **Test condition – điều kiện kiểm thử** | **Precondition – tiền điều kiện** |
| --- | --- | --- |
| Vai trò | **Khía cạnh cần kiểm chứng** | **Trạng thái phải đúng trước khi ca chạy** |
| Ví dụ | “Không vượt quá sức chứa lớp” | “Lớp L có đúng 30 đăng ký đã xác nhận” |
| Vị trí thường gặp | Danh sách điều kiện, kế hoạch, ma trận truy vết | Phần setup hoặc precondition của từng test case |
| Mục đích | Quyết định **kiểm gì và bao phủ đến đâu** | Bảo đảm **kết quả chạy có thể diễn giải được** |

Câu “người dùng đã đăng nhập” có thể xuất hiện trong cả hai vai trò tùy mục đích: nếu kiểm tra cơ chế đăng nhập, nó có thể là một khía cạnh cần kiểm; nếu kiểm tra sức chứa lớp, việc đã đăng nhập chỉ là **tiền điều kiện**. Cần đọc **mục tiêu** thay vì gắn nhãn theo từ ngữ.

## 3. Ca kiểm thử: biến điều kiện thành phép phán định cụ thể

**Ca kiểm thử (test case)** mô tả một tập tiền điều kiện, đầu vào, hành động (khi có), kết quả kỳ vọng và hậu điều kiện được xây dựng từ một hay nhiều điều kiện kiểm thử. Nó đưa ra **một phép kiểm chứng đủ cụ thể** để người thực hiện hoặc chương trình có thể đối chiếu expected với actual.

Một test case tốt cần trả lời:

1. **Mục tiêu:** kiểm chứng quy tắc hoặc rủi ro nào? Có ID điều kiện/yêu cầu liên quan không?
2. **Tiền điều kiện:** trạng thái gì phải tồn tại trước khi chạy? Môi trường/build/quyền/fixture nào liên quan?
3. **Dữ liệu đầu vào:** giá trị cụ thể, phân nhóm dữ liệu và biên nào được chọn?
4. **Hành động/kích thích:** người dùng/API/sự kiện phải làm gì?
5. **Expected/oracle:** hệ thống phải trả gì, thay đổi gì, và **không** được làm gì?
6. **Hậu điều kiện mong đợi:** trạng thái cuối cần kiểm tra là gì?
7. **Điểm quan sát:** lấy actual từ response, UI, dữ liệu lưu, log hoặc nguồn được phép nào?

Đừng chỉ viết “kiểm tra đăng ký thành công”. Câu đó không thể hiện rõ lúc nào thành công, thành công là một HTTP response hay đã lưu bản ghi, và hậu quả nếu gửi lặp.

### 3.1. Các thành phần của một bản mô tả test case

| Trường | Nội dung hữu ích | Ví dụ |
| --- | --- | --- |
| **ID, tên** | Định danh ổn định và mục tiêu | TC-REG-02 – từ chối khi lớp đã đủ |
| **Truy vết** | ID điều kiện và yêu cầu | CT-REG-01 / REQ-CAP-01 |
| **Cấp độ/loại** | Unit, API, integration, E2E, security, performance... | API/integration chức năng |
| **Ưu tiên/rủi ro** | Vì sao cần kiểm tra sớm hoặc sâu | Ngăn bán quá số chỗ |
| **Tiền điều kiện** | Trạng thái, quyền, fixture, phiên bản, phụ thuộc | Lớp còn 0 chỗ; tài khoản A đủ quyền |
| **Dữ liệu** | Input có giá trị rõ ràng, danh tính thử | courseId=L30, user=A |
| **Hành động** | Kích thích hệ thống | A yêu cầu đăng ký L30 |
| **Expected** | Phản hồi và hậu trạng thái đã được quy định | Từ chối; không có bản ghi mới; tổng vẫn 30 |
| **Điểm quan sát** | Nơi lấy evidence khách quan | Response và số bản ghi CONFIRMED |
| **Hậu điều kiện/cleanup** | Trạng thái sau test, bảo đảm độc lập | Lớp không đổi; thu hồi dữ liệu thử nếu đã tạo |

Không nhất thiết tất cả công cụ lưu test case theo cùng template. Có nhóm viết **test case mức cao (high-level)** rồi dữ liệu hóa khi thực thi; có nhóm lưu trực tiếp ca chi tiết trong mã test. Dù hình thức nào, **oracle và điều kiện đủ để diễn giải kết quả** phải rõ ràng.

### 3.2. Expected và actual nằm ở đâu?

**Expected** được xây dựng trước khi chạy, dựa trên căn cứ kiểm thử. **Actual** chỉ xuất hiện trong **một lần thực thi** với build, dữ liệu và môi trường cụ thể. Nếu lưu chung trong hệ thống quản lý test, vẫn phải phân biệt bản thiết kế test case với bản ghi kết quả (test run).

Ví dụ:

> TC-REG-02 dự kiến: API từ chối yêu cầu của A và lớp vẫn có 30 đăng ký CONFIRMED. Lần chạy ngày X trên build B: API trả mã 201 và lưu bản ghi thứ 31. Kết luận **FAIL**, sau khi xác minh fixture và căn cứ chính xác.

Việc API trả 201 trong một lần chạy là **quan sát thực tế**, không có lý do tự cập nhật expected thành 201 chỉ để ca “xanh”.

## 4. Thủ tục kiểm thử: tổ chức việc chạy và thu bằng chứng

**Thủ tục kiểm thử (test procedure)** mô tả **trình tự** cần thực hiện một hoặc nhiều ca kiểm thử, cùng những hoạt động cần thiết để thiết lập trạng thái ban đầu, quản lý dữ liệu, thao tác, quan sát và dọn dẹp sau khi thực thi. Tùy công cụ/nhóm, tài liệu có thể được gọi là *test procedure specification*, *test execution procedure* hoặc một *runbook*.

Ca kiểm thử tập trung vào **một phép phán định**; thủ tục tập trung vào **cách thi hành các phép phán định một cách lặp lại và an toàn**. Một thủ tục có thể gọi nhiều ca theo trình tự, hoặc chỉ một ca phức tạp; nhiều thủ tục cũng có thể tái sử dụng cùng một ca trong các môi trường khác nhau.

### 4.1. Những phần thường có trong thủ tục

| Thành phần | Cần xác định | Rủi ro nếu thiếu |
| --- | --- | --- |
| **Phạm vi và danh sách ca** | Test case nào, phiên bản nào, thứ tự có quan trọng không? | Bỏ sót hoặc chạy sai kịch bản |
| **Môi trường/build** | Base URL, phiên bản ứng dụng, feature flag, phụ thuộc thật/mô phỏng | Kết quả không đại diện hoặc khó tái hiện |
| **Setup dữ liệu và quyền** | Tạo tài khoản thử, lớp, số đăng ký, trạng thái trước test | FAIL giả do dữ liệu cũ hoặc tài khoản sai |
| **Bước chạy/điều khiển** | Ai gửi yêu cầu nào, khi nào, theo thứ tự nào? | Hai người chạy cho kết quả khác |
| **Đồng bộ/điểm dừng** | Chờ phản hồi/trạng thái nào; thời hạn chờ bao lâu? | Đọc dữ liệu quá sớm và kết luận sai |
| **Thu bằng chứng** | Response, ID, timestamp, trạng thái, log đã che thông tin nhạy cảm | Không xác định được actual và nguyên nhân |
| **Xử lý khi bị chặn** | Nếu setup hoặc phụ thuộc lỗi, ghi trạng thái gì, có chạy tiếp không? | Đánh dấu PASS khi chưa kiểm tra |
| **Teardown/khôi phục** | Xóa fixture, trả tài nguyên, không ảnh hưởng test khác | Test sau bị nhiễu; tồn dữ liệu rác |

Thủ tục cần đủ chi tiết cho người/chương trình thực hiện đúng. Không nhất thiết chép lặp tất cả expected của ca vào mỗi bước thủ tục: có thể **tham chiếu ID test case** và mô tả cách đo kết quả. Việc tách này giúp bảo trì khi một quy tắc thay đổi.

### 4.2. Test procedure khác test script và test suite

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Test case** | Phép kiểm chứng cụ thể, có oracle | Lớp đủ 30 thì không tạo thêm đăng ký |
| **Test procedure** | Cách tổ chức setup, thực thi một/nhiều ca, kiểm tra và teardown | Seed lớp 30 người, chạy TC-REG-02, kiểm tra DB, xóa dữ liệu |
| **Test script** | Chỉ dẫn thực thi được bằng mã hoặc chuỗi thao tác chi tiết; thường hiện thực một phần/toàn bộ thủ tục | Script API tự tạo fixture, gửi request, assert và cleanup |
| **Test suite** | Tập hợp các test case hoặc các thủ tục theo mục tiêu chạy chung | Bộ regression đăng ký khóa học |
| **Test run/execution record** | Một lần chạy thực tế của ca/thủ tục trên môi trường nhất định | Build B, staging, 9 ca PASS, 1 FAIL, có evidence |

Trong giao tiếp hằng ngày, nhóm có thể gọi một file automation là “test case” hoặc một checklist là “procedure”. Cách đặt tên linh hoạt, nhưng **cần tách ý nghĩa thiết kế của phép kiểm chứng, cách thực thi và kết quả đã quan sát**.

### 4.3. Tính lặp lại không có nghĩa phụ thuộc cứng vào test trước

Một thủ tục có thể chạy nhiều ca liên tiếp để tiết kiệm setup, nhưng nên tránh kiểu “TC-02 chỉ chạy được vì TC-01 vừa tạo một đăng ký ngầm”. Nếu có phụ thuộc cần thiết, phải **công bố rõ và kiểm soát** nó; tốt hơn nên có fixture giúp ca quan trọng chạy độc lập khi cần điều tra.

Một test case độc lập sẽ dễ chạy lại, chia nhỏ, phân phối trong CI và khoanh vùng lỗi. Với những kịch bản thực sự cần thứ tự (ví dụ hành trình đăng ký → xác nhận → hủy), thủ tục phải mô tả **chuyển trạng thái được mong đợi**, thay vì dựa vào thứ tự ngẫu nhiên trong bộ chạy.

## 5. Ví dụ xuyên suốt: đăng ký khóa học có giới hạn 30 chỗ

Giả sử đội phát triển một **hệ thống đăng ký khóa học minh họa**. Để học cách phân biệt ba khái niệm, ta chốt **căn cứ kiểm thử** rõ ràng trước:

**REQ-CAP-01:** Mỗi lớp có sức chứa tối đa **30 đăng ký ở trạng thái CONFIRMED**. Lớp đang có từ 0 đến 29 đăng ký CONFIRMED có thể tiếp nhận thêm một học viên đủ điều kiện nếu người đó chưa đăng ký lớp. Khi đã có 30, yêu cầu mới phải bị từ chối. Không có danh sách chờ trong phạm vi ví dụ.

**REQ-AUTH-02:** Chỉ tài khoản học viên **ACTIVE** và có quyền đăng ký lớp mới được tạo đăng ký. Tài khoản INACTIVE phải bị từ chối.

**REQ-API-03:** API **POST /courses/{courseId}/registrations** trả **201** cùng **registrationId** khi tạo và lưu thành công đăng ký CONFIRMED; trả **409** khi lớp đã đủ và **403** khi tài khoản không đủ quyền. Các mã này là **hợp đồng giả định của ví dụ**, không phải mã bắt buộc cho mọi hệ thống.

**REQ-IDEM-04:** Với cùng user, cùng lớp, cùng dữ liệu yêu cầu và cùng khóa **Idempotency-Key** hợp lệ, lần gửi lặp sau khi lần đầu đã lưu trả về cùng registrationId, không tạo thêm bản ghi. Giả sử hợp đồng dùng **200** cho yêu cầu lặp đã được xử lý thành công.

**REQ-CONC-05:** Hai yêu cầu hợp lệ cạnh tranh **một chỗ cuối** không được cùng tạo hai đăng ký CONFIRMED. Việc kiểm tra chỗ và ghi nhận phải bảo đảm bất biến sức chứa.

**Bất biến để đối chiếu:**

~~~text
0 <= count(registrations where course_id = L30 and status = CONFIRMED) <= 30
~~~

Ví dụ giả định các đăng ký **PENDING** không tồn tại trong luồng đang kiểm thử. Nếu sản phẩm thật có PENDING giữ chỗ, phải làm rõ chúng có chiếm sức chứa không trước khi thiết kế ca.

### 5.1. Xác định test item và điều kiện kiểm thử từ căn cứ

**Test item:** API đăng ký lớp học và phần dữ liệu duy trì trạng thái CONFIRMED của lớp L30. Phạm vi gồm quyết định đăng ký, phản hồi và tính nhất quán bản ghi; không gồm thanh toán, email hay quy trình chờ duyệt.

| Test condition ID | Điều cần kiểm chứng | Căn cứ | Rủi ro chính |
| --- | --- | --- | --- |
| **CT-REG-01** | Tôn trọng sức chứa tại các trạng thái còn chỗ/đầy chỗ | REQ-CAP-01, REQ-API-03 | Bán quá chỗ hoặc từ chối học viên hợp lệ |
| **CT-REG-02** | Quyền ACTIVE/INACTIVE được thực thi phía server | REQ-AUTH-02, REQ-API-03 | Truy cập trái quyền |
| **CT-REG-03** | Gửi lặp yêu cầu hợp lệ không tạo dữ liệu trùng | REQ-IDEM-04 | Đăng ký trùng, khó đối soát |
| **CT-REG-04** | Đăng ký đồng thời giữ bất biến sức chứa | REQ-CONC-05, REQ-CAP-01 | Vượt 30 chỗ trong race condition |
| **CT-REG-05** | Không báo tạo thành công khi chưa lưu thành công | REQ-API-03 | Phản hồi success giả, mất đăng ký |

CT-REG-01 liên quan nhiều trạng thái dữ liệu; CT-REG-04 là trường hợp rủi ro đồng thời cần được kiểm tra riêng vì một phép thử tuần tự có thể không kích hoạt được failure.

### 5.2. Tạo test case cho CT-REG-01

| Test case ID | Tiền điều kiện dữ liệu | Hành động | Expected và điểm quan sát |
| --- | --- | --- | --- |
| **TC-REG-01** – còn một chỗ | Lớp L30 có **29** đăng ký CONFIRMED; A ACTIVE đủ quyền, chưa đăng ký | A gọi POST để đăng ký lớp L30 | 201 + registrationId; có đúng **30** đăng ký CONFIRMED; tồn tại bản ghi của A |
| **TC-REG-02** – lớp đã đầy | Lớp L30 có **30** đăng ký CONFIRMED; B ACTIVE đủ quyền, chưa đăng ký | B gọi POST để đăng ký L30 | 409; không sinh đăng ký của B; tổng vẫn **30** |
| **TC-REG-03** – lớp trống | Lớp L30 có **0** đăng ký CONFIRMED; C ACTIVE đủ quyền, chưa đăng ký | C gọi POST để đăng ký L30 | 201 + registrationId; tổng chuyển thành **1**; có bản ghi của C |

Các ca trên khác nhau ở **tiền điều kiện và kết quả kỳ vọng** mặc dù thao tác API gần giống nhau. Nếu chỉ chạy TC-REG-01, ta **chưa kiểm tra được** hệ thống từ chối đúng khi đầy chỗ; một condition có thể cần nhiều ca.

### 5.3. Tạo các ca cho quyền, gửi lặp và đồng thời

| Test case ID | Điều kiện liên quan | Trạng thái chuẩn bị | Hành động và oracle |
| --- | --- | --- | --- |
| **TC-REG-04** – tài khoản không đủ quyền | CT-REG-02 | Lớp còn chỗ; D INACTIVE | D gửi đăng ký → **403**, không có bản ghi của D, tổng không đổi |
| **TC-REG-05** – gửi lại cùng khóa | CT-REG-03 | Lớp còn ít nhất một chỗ; E ACTIVE, chưa đăng ký | Gửi một lần được 201 + ID; gửi lại cùng khóa/dữ liệu được 200 và **cùng ID**; tổng chỉ tăng một |
| **TC-REG-06** – hai người tranh chỗ cuối | CT-REG-04, CT-REG-01 | Lớp có 29 CONFIRMED; F và G đều ACTIVE, chưa đăng ký | Gửi hai yêu cầu đồng thời; **chỉ một 201**, yêu cầu còn lại nhận 409 theo hợp đồng minh họa; tổng cuối **30**, không vượt bất biến |
| **TC-REG-07** – lỗi lưu trữ | CT-REG-05 | Lớp còn chỗ; H ACTIVE; kiểm soát lỗi storage bằng môi trường thử | Tạo lỗi lưu; không được trả 201 + ID cho bản ghi chưa tồn tại; không có bản ghi CONFIRMED giả |

Với TC-REG-07, quy tắc **không báo thành công khi chưa lưu** đã rõ, nhưng **mã lỗi cụ thể khi storage thất bại chưa được chốt**. Ta có thể khẳng định điều kiện an toàn này, còn mã phản hồi chi tiết cần làm rõ trong hợp đồng nếu muốn test chính xác. Đây là ví dụ về việc **không tự bổ sung oracle**.

### 5.4. Mô tả đầy đủ một ca để thấy ranh giới với thủ tục

**TC-REG-02 – từ chối đăng ký khi lớp đầy**

| Thuộc tính | Giá trị |
| --- | --- |
| **ID / tên** | TC-REG-02 – từ chối đăng ký khi số CONFIRMED bằng sức chứa |
| **Căn cứ và condition** | REQ-CAP-01, REQ-API-03 / CT-REG-01 |
| **Test item** | API POST đăng ký lớp và kho dữ liệu CONFIRMED |
| **Cấp độ** | API/integration chức năng |
| **Mức ưu tiên** | Cao nếu vượt số chỗ gây hủy đăng ký và khiếu nại |
| **Precondition** | Dữ liệu lớp L30 có đúng 30 CONFIRMED, B ACTIVE đủ quyền, B chưa đăng ký; API và DB sẵn sàng |
| **Input** | courseId=L30, token của B, yêu cầu tạo một đăng ký |
| **Action** | Gửi yêu cầu đăng ký lớp |
| **Expected response** | Mã **409** theo hợp đồng ví dụ, không có ID đăng ký mới |
| **Expected hậu trạng thái** | Không tạo bản ghi CONFIRMED của B; tổng số CONFIRMED vẫn **30** |
| **Điểm đo** | HTTP response; truy vấn dữ liệu từ nguồn có thẩm quyền sau khi yêu cầu đã hoàn tất |
| **Tiêu chí phán định** | PASS nếu response và hậu trạng thái đều đúng; FAIL nếu chấp nhận vượt hoặc có sai lệch đáng tin |

Bảng trên mô tả **một ca kiểm thử có thể tái sử dụng**. Nó chưa chỉ rõ seed dữ liệu bằng công cụ nào, thao tác chuẩn bị trong bao nhiêu bước, thu log ở đâu, xử lý khi setup thất bại ra sao hoặc dọn dẹp thế nào. Những chi tiết ấy nằm trong **thủ tục kiểm thử**.

## 6. Viết một thủ tục kiểm thử cho bộ ca đăng ký

**Procedure ID:** TP-REG-CAPACITY-01  
**Mục tiêu:** chạy một phần bộ API regression nhằm chứng minh điều kiện sức chứa ở trạng thái còn chỗ và đầy chỗ.  
**Các ca:** TC-REG-01, TC-REG-02, TC-REG-03.  
**Môi trường:** staging hoặc môi trường integration được phép dùng dữ liệu giả lập, API và DB theo cùng build; phương thức chuẩn bị dữ liệu đã được nhóm thống nhất.

### 6.1. Các bước procedure minh họa

| Bước | Hoạt động | Kết quả/bằng chứng cần giữ |
| ---: | --- | --- |
| **P1** | Ghi build, cấu hình liên quan, hợp đồng API phiên bản dùng để test | Build ID, môi trường, thời điểm |
| **P2** | Tạo lớp thử biệt lập có sức chứa 30; tạo tài khoản ACTIVE riêng cho A/B/C | ID lớp và tài khoản thử, thông tin không chứa bí mật |
| **P3** | Thiết lập lớp có đúng 29 CONFIRMED và bảo đảm A chưa đăng ký | Kiểm tra tổng trước test và quyền của A |
| **P4** | Chạy **TC-REG-01**; chờ xử lý hoàn tất, đọc response và trạng thái sau cùng | Actual: response, registrationId, tổng CONFIRMED |
| **P5** | Khôi phục/thiết lập lớp về đúng 30 CONFIRMED; xác nhận B chưa đăng ký | Bằng chứng precondition TC-REG-02 |
| **P6** | Chạy **TC-REG-02**; kiểm tra cả phản hồi và dữ liệu sau yêu cầu | Actual: 409, không có bản ghi B, tổng 30 |
| **P7** | Thiết lập lớp thử khác/đặt lại trạng thái về 0; xác nhận C chưa đăng ký | Bằng chứng precondition TC-REG-03 |
| **P8** | Chạy **TC-REG-03** và kiểm tra dữ liệu đã lưu | Actual: 201, ID, tổng 1 |
| **P9** | Ghi kết quả riêng từng ca, liên kết evidence và issue nếu FAIL | PASS/FAIL/BLOCKED/INCONCLUSIVE và nguyên nhân |
| **P10** | Xóa/khôi phục dữ liệu thử, trả quyền/tài nguyên, xác nhận cleanup | Không để fixture ảnh hưởng lượt chạy tiếp |

**Điều cốt lõi:** khi chạy TC-REG-02, cần bảo đảm lớp thực sự có 30 đăng ký. Không được mặc nhiên lấy kết quả từ TC-REG-01 rồi cho rằng trạng thái “chắc đã đủ”; thao tác chuẩn bị ở P5 phải **xác minh lại precondition**. Nên tạo các fixture độc lập khi cần chạy song song hoặc chạy lại một ca riêng.

### 6.2. Thủ tục cho test đồng thời cần thêm cơ chế gì?

TC-REG-06 yêu cầu hai tác nhân **thật sự tranh chỗ cuối**. Một thủ tục chỉ “nhấn đăng ký A rồi nhấn đăng ký B” không kích hoạt đúng điều kiện race condition:

1. Khởi tạo lớp với **29 CONFIRMED**; tạo tài khoản F, G độc lập và hợp lệ.
2. Chuẩn bị hai yêu cầu đăng ký với hai khóa yêu cầu khác nhau; chỉ dùng công cụ test được phép.
3. Đồng bộ điểm bắt đầu hoặc điều khiển phát hai request với độ chồng lấp phù hợp; ghi request ID và thời điểm.
4. Chờ cả hai hoàn tất hoặc đến timeout có căn cứ; lấy response của từng request.
5. Kiểm tra **trạng thái cuối** từ nguồn dữ liệu có thẩm quyền: không quá 30 CONFIRMED, chỉ một bản đăng ký mới hợp lệ.
6. Nếu phát hiện vượt 30, ghi failure cùng ID/trạng thái để tái hiện và điều tra. Nếu không tái hiện sau các lần thử, chỉ báo “không quan sát failure trong phạm vi đã chạy”, **không tuyên bố chứng minh tuyệt đối không có race condition**.
7. Teardown dữ liệu và tài khoản thử, không làm thay đổi lớp thật.

Cần review **bất biến và cơ chế đồng thời của thiết kế** song song với test động; không có số lần chạy cố định đủ để bao phủ mọi lịch xen kẽ có thể xảy ra.

### 6.3. Khi nào thủ tục phải dừng?

Một procedure nên định nghĩa cách xử lý lỗi setup:

- Nếu không tạo được fixture đúng 30 CONFIRMED, **TC-REG-02 chưa được thực thi hợp lệ**; thường ghi BLOCKED, sửa fixture hoặc môi trường trước khi chạy lại.
- Nếu API trả response nhưng không thể đọc dữ liệu cuối từ nguồn có thẩm quyền, **chưa đủ bằng chứng** để kết luận toàn bộ test case PASS; ghi INCONCLUSIVE hoặc trạng thái tương đương theo quy ước nhóm.
- Nếu expected và actual khác nhau trong điều kiện hợp lệ, ghi FAIL, **không tự đổi expected**. Khởi tạo điều kiện sạch và lặp lại khi cần xác minh.
- Nếu có failure nghiêm trọng khiến những ca sau không thể chạy an toàn, procedure phải dừng phần liên quan, ghi những ca chưa chạy, báo người phụ trách và xử lý theo chính sách dự án.

Một bộ test “đã đi qua tất cả các bước” không có nghĩa tất cả ca đã PASS. Tình trạng thực thi và tình trạng chất lượng phải được ghi riêng.

## 7. Từ procedure thủ công sang automation

Một ca kiểm thử có thể thực hiện **thủ công** hoặc **tự động** mà vẫn giữ cùng mục tiêu và oracle. Khác biệt chủ yếu ở cách điều khiển, thiết lập dữ liệu, đo và báo cáo.

### 7.1. Minh họa thủ tục thủ công

Người kiểm thử đăng nhập công cụ thử API, tạo fixture qua giao diện quản trị thử nghiệm hoặc endpoint được phép, gửi request, kiểm tra body/status và truy vấn dữ liệu đăng ký. Người đó ghi đúng build, precondition, ID bản ghi và bằng chứng. Phù hợp khi luồng mới, đặc tả còn thay đổi hoặc cần khám phá yếu tố tương tác.

### 7.2. Minh họa mã giả tự động cho TC-REG-02

~~~text
test("TC-REG-02: lớp đủ 30 thì không chấp nhận đăng ký thêm"):
    env = createIsolatedTestEnvironment()
    course = env.createCourse(capacity=30)
    env.createConfirmedRegistrations(course, count=30)
    user = env.createActiveEligibleStudent()

    assert env.countConfirmed(course) == 30
    assert env.registrationExists(course, user) == false

    response = env.api.register(course, user)
    env.waitUntilRegistrationDecisionIsFinal(response)

    assert response.status == 409
    assert env.countConfirmed(course) == 30
    assert env.registrationExists(course, user) == false

    env.cleanup()
~~~

Đây là **mã giả mô tả ý tưởng**, không phải code có thể chạy trên một repository cụ thể. Trong code test thật, cleanup cần thực thi ngay cả khi assertion lỗi (ví dụ qua cơ chế teardown/finally của framework) để tránh fixture bẩn. Đồng thời, hàm chờ phải dựa trên **trạng thái nghiệp vụ và cơ chế quan sát đáng tin**, không chỉ cố định chờ vài giây.

### 7.3. Điều gì vẫn giữ nguyên khi tự động hóa?

| Yếu tố | Thủ công | Tự động |
| --- | --- | --- |
| Test condition | CT-REG-01 | **Giống mục tiêu** |
| Test case | TC-REG-02 với precondition và expected rõ | **Giống oracle**, có thể biểu diễn thành assertions |
| Test procedure | Người thực hiện setup/gửi/đo/cleanup | Framework thực hiện setup/gửi/đo/cleanup |
| Evidence | Ảnh hoặc response/record/log liên quan | Artifact, logs, response, trace và kết quả CI |
| Rủi ro | Dễ thao tác không nhất quán, tốn sức lặp | Có thể flaky, script lỗi, mock không đại diện |

Tự động hóa làm chạy lặp nhanh và nhất quán hơn khi thiết kế tốt; **nó không biến một test case sai oracle thành đúng**, và không tự tạo thêm độ bao phủ ngoài những điều kiện đã được mã hóa.

## 8. Quan hệ giữa điều kiện, ca và thủ tục không nhất thiết một–một

Hãy hình dung các quan hệ:

~~~mermaid
flowchart LR
    R1["REQ-CAP-01"] --> C1["CT-REG-01: sức chứa"]
    R2["REQ-CONC-05"] --> C2["CT-REG-04: đồng thời"]
    C1 --> T1["TC-REG-01: 29 chỗ"]
    C1 --> T2["TC-REG-02: 30 chỗ"]
    C1 --> T3["TC-REG-06: tranh chỗ cuối"]
    C2 --> T3
    T1 --> P1["TP-REG-CAPACITY-01"]
    T2 --> P1
    T3 --> P2["TP-REG-CONCURRENT-01"]
~~~

Một **test condition** có thể sinh nhiều ca (CT-REG-01 → TC-01/02/06). Một **test case** có thể kiểm tra nhiều điều kiện có liên quan (TC-REG-06 → CT-REG-01 và CT-REG-04). Một **procedure** có thể tổ chức nhiều ca (TP-REG-CAPACITY-01), và một ca có thể được thực hiện lại bằng các procedure khác nhau (ví dụ chạy qua API staging hoặc bộ regression sau deploy).

### 8.1. Bảng truy vết mẫu

| Căn cứ | Test condition | Test case | Procedure | Evidence cần thu |
| --- | --- | --- | --- | --- |
| REQ-CAP-01 | CT-REG-01 | TC-REG-01, 02, 03 | TP-REG-CAPACITY-01 | HTTP và tổng CONFIRMED cuối |
| REQ-AUTH-02 | CT-REG-02 | TC-REG-04 | TP-REG-AUTH-01 | 403, không sinh dữ liệu |
| REQ-IDEM-04 | CT-REG-03 | TC-REG-05 | TP-REG-RETRY-01 | Cùng ID, không có bản ghi trùng |
| REQ-CONC-05 | CT-REG-04 và CT-REG-01 | TC-REG-06 | TP-REG-CONCURRENT-01 | Hai response và bất biến cuối |
| REQ-API-03 | CT-REG-05 | TC-REG-07 | TP-REG-FAILURE-01 | Không xác nhận giả khi lưu thất bại |

Bảng này hỗ trợ **phân tích tác động khi thay đổi yêu cầu**, ví dụ sức chứa từ 30 sang 40 khiến nhóm cần rà lại các ca dữ liệu biên và fixture, cũng như thủ tục dùng mốc 30. Không nên chỉ thay hằng số trong code test mà quên xác minh điều kiện và oracle theo yêu cầu mới.

### 8.2. Truy vết theo hai chiều

- **Từ yêu cầu xuống:** quy tắc quan trọng đã có test condition, đủ test case và phương thức chạy chưa?
- **Từ kết quả lên:** một lần test FAIL chứng minh sai lệch so với quy tắc nào? Rủi ro nghiệp vụ nào bị ảnh hưởng? Ai phải quyết định?

Ví dụ TC-REG-06 FAIL vì tạo 31 CONFIRMED: kết quả liên kết tới CT-REG-04, CT-REG-01, REQ-CONC-05, REQ-CAP-01 và rủi ro vượt sức chứa. Báo cáo chỉ ghi “concurrency test failed” sẽ bỏ lỡ ý nghĩa nghiệp vụ.

## 9. Thiết kế điều kiện và ca kiểm thử theo kỹ thuật chọn dữ liệu

Không thể kiểm tra mọi giá trị và mọi tổ hợp trạng thái. Sau khi có điều kiện kiểm thử, chọn ca đại diện dựa trên **rủi ro, phân nhóm dữ liệu, biên và tương tác quan trọng**.

### 9.1. Phân hoạch tương đương và giá trị biên

Với CT-REG-01, đầu vào không chỉ là số 30 mà là **trạng thái đã có bao nhiêu CONFIRMED** trước khi một người mới đăng ký:

| Nhóm trạng thái | Giá trị mẫu | Ý định của ca |
| --- | ---: | --- |
| Lớp trống | 0 | Chấp nhận và chuyển đúng 0 → 1 |
| Trong khoảng hợp lệ | 15 | Chấp nhận khi còn chỗ nhiều |
| Sát biên trên | 29 | Chấp nhận đúng một đăng ký cuối |
| Đúng biên trên | 30 | Từ chối mọi đăng ký mới |
| Trạng thái không hợp lệ | 31 | Không nên có trạng thái này nếu bất biến được duy trì; cần test bảo vệ/phục hồi theo hợp đồng |

**Lưu ý:** không được tự tạo trạng thái 31 trong production chỉ để thử. Nếu môi trường thử có cơ chế seed dữ liệu bất thường, cần quy định hệ thống phải xử lý ra sao khi gặp dữ liệu legacy không hợp lệ; khi chưa có oracle, lập điều kiện cần làm rõ thay vì tự tuyên bố test FAIL.

### 9.2. Bảng quyết định cho quyền và sức chứa

| Tài khoản | Số CONFIRMED trước | Kỳ vọng theo quy tắc ví dụ | Ca đại diện |
| --- | ---: | --- | --- |
| ACTIVE, đủ quyền | 29 | Chấp nhận, tổng thành 30 | TC-REG-01 |
| ACTIVE, đủ quyền | 30 | Từ chối vì đầy | TC-REG-02 |
| INACTIVE | 29 | Từ chối vì không đủ quyền | TC-REG-04 |
| INACTIVE | 30 | Từ chối, nhưng **mã lỗi ưu tiên** cần hợp đồng rõ nếu nhiều lỗi đồng thời | Cần ca bổ sung khi oracle được chốt |

Hàng cuối cho thấy hai điều kiện có thể cùng không đạt. Nếu hệ thống trả 403 trước 409 hoặc ngược lại, việc chọn mã nào là **quy tắc ưu tiên lỗi** cần xác định. Không thể tự áp một thứ tự cho mọi API.

### 9.3. Kiểm thử chuyển trạng thái

Nếu một đăng ký có các trạng thái DRAFT, CONFIRMED, CANCELLED, hãy xác định chuyển trạng thái hợp lệ trước khi đặt ca. Ví dụ từ CONFIRMED sang CANCELLED có giải phóng một chỗ hay không? Chỉ khi yêu cầu đã trả lời câu hỏi đó mới thiết kế test kiểm tra số chỗ sau hủy.

Khi không có quy tắc, **không lấp khoảng trống bằng giả định ngầm**. Hãy ghi CT cần làm rõ và ưu tiên theo hậu quả, nhất là khi sai trạng thái ảnh hưởng tới số chỗ, phí hoặc thông báo.

## 10. Chọn mức kiểm thử và loại kiểm thử từ điều kiện

Cùng một điều kiện ở mức nghiệp vụ có thể được kiểm chứng bằng **những ca khác nhau ở các cấp độ**:

| Test condition | Cấp độ/loại phù hợp | Ca tiêu biểu | Điểm đo quan trọng |
| --- | --- | --- | --- |
| Không vượt 30 chỗ | Unit | Hàm quyết định với count=29 và 30 | Quyết định đúng/sai |
| Không vượt 30 chỗ | Integration/API | TC-REG-01 và 02 với DB thật trong môi trường thử | Response và dữ liệu cuối |
| Không vượt 30 chỗ khi đồng thời | Integration/concurrency | TC-REG-06 | Bất biến dữ liệu sau hai yêu cầu |
| Quyền đăng ký | API/security | TC-REG-04 và các ca trái quyền | Backend từ chối và không tạo bản ghi |
| Dữ liệu phản hồi nhất quán | System/E2E | Học viên đăng ký qua UI rồi truy vấn lại | Trạng thái UI, API và bản ghi |
| Người dùng hiểu đăng ký đã xác nhận | Validation/usability | Người dùng mới hoàn thành tác vụ và giải thích trạng thái | Kết quả nhiệm vụ và cách hiểu trạng thái |
| Thời gian xử lý dưới tải | Performance | N người đăng ký đồng thời theo tải đã chốt | Phân phối độ trễ, tỷ lệ lỗi, trạng thái cuối |

**Unit PASS** không chứng minh database giữ sức chứa an toàn khi đồng thời; **E2E PASS** ở một người dùng không chứng minh tất cả giá trị biên đúng; **API đúng hợp đồng** chưa chắc người dùng hiểu trạng thái. Độ sâu và điểm quan sát cần xuất phát từ rủi ro của điều kiện kiểm thử.

### 10.1. Điều kiện về chất lượng phi chức năng

Ví dụ “chức năng đăng ký phải nhanh” chưa phải oracle đủ rõ. Cần chốt **thước đo, tải, môi trường, ngưỡng, thời gian và phép đo**:

> CT-PERF-01: Trong môi trường có cấu hình mục tiêu, với mô hình tải đã xác định, 95% yêu cầu đăng ký phải có thời gian phản hồi không vượt ngưỡng T và tỷ lệ lỗi không vượt E.

Sau đó ca kiểm thử chọn một **kịch bản tải cụ thể**, số người dùng ảo, thời lượng, dữ liệu và tiêu chí đo. Thủ tục hiệu năng mô tả warm-up, ramp-up, cách theo dõi chỉ số, điều kiện dừng và dọn dẹp. Nếu chưa có T/E được phê duyệt, chỉ có thể thu dữ liệu thăm dò, **chưa kết luận đạt hay không đạt**.

## 11. Kiểm thử dựa trên rủi ro: ưu tiên mức nào?

Không phải mọi condition cần số ca ngang nhau. Hãy đánh giá **khả năng xảy ra failure** và **mức độ tác động nếu xảy ra**, đồng thời cân nhắc bằng chứng về hệ thống hiện có.

| Điều kiện | Hậu quả nếu sai | Độ sâu kiểm tra gợi ý | Vì sao |
| --- | --- | --- | --- |
| Sức chứa không bị vượt | Hủy đăng ký, tranh chấp chỗ, mất niềm tin | Biên + integration + đồng thời | Tác động nghiệp vụ trực tiếp |
| Quyền server đối với dữ liệu đăng ký | Lộ dữ liệu, cấp quyền sai | Negative tests theo vai trò và review quyền | Hậu quả bảo mật đáng kể |
| Gửi lặp không sinh bản ghi trùng | Dữ liệu khó đối soát, gửi thông báo sai | Retry, timeout, gửi đồng thời theo hợp đồng | Rủi ro ở mạng và trạng thái |
| Người dùng hiểu trạng thái | Bỏ dở hoặc tin đã đăng ký khi chưa có chỗ | Validation theo tác vụ người dùng mục tiêu | Có thể sai trải nghiệm dù API đúng |
| Icon trang trí hiển thị đúng | Chủ yếu tác động thẩm mỹ nếu không gây hiểu sai | Kiểm tra UI ở thiết bị liên quan | Thường thấp hơn rủi ro tiền/dữ liệu |

**Số test case không phải thước đo chất lượng duy nhất.** Mười ca chỉ kiểm tra giao diện có thể không giá trị bằng hai ca liên quan mất dữ liệu hoặc quyền. Một điểm quan trọng là chọn **test condition trước**, rồi đánh giá các lớp dữ liệu và hành vi cần thiết cho condition đó.

### 11.1. Ví dụ báo cáo bao phủ có ý nghĩa

Yếu: “Đã chạy 36 ca; 35 PASS, 1 FAIL.”

Tốt hơn:

> “CT-REG-01 có bằng chứng ở dữ liệu 0, 29, 30 và integration; chưa hoàn thành TC-REG-06 về tranh chỗ cuối. CT-REG-02 đã kiểm tài khoản INACTIVE nhưng còn thiếu tình huống nhiều lý do từ chối. CT-REG-03 chưa có mô phỏng response thất lạc. Rủi ro vượt sức chứa khi đồng thời và đăng ký trùng sau retry vẫn mở.”

Điều này giúp người quyết định nhìn thấy **condition quan trọng chưa có bằng chứng**, thay vì một tỷ lệ PASS có thể gây cảm giác an toàn giả.

## 12. Một quy trình thực hành để chuyển từ yêu cầu sang thủ tục

### Bước 1 – Chốt căn cứ và phạm vi

Đọc yêu cầu, tiêu chí, thiết kế và rủi ro liên quan; lưu ID/phiên bản. Hỏi rõ hành vi nào áp dụng, đối tượng nào sử dụng, môi trường và giới hạn nào có ý nghĩa.

**Sản phẩm:** REQ được chốt và test item rõ ràng. Nếu yêu cầu mơ hồ (ví dụ sức chứa có tính PENDING không), nêu câu hỏi thay vì tự đặt expected.

### Bước 2 – Liệt kê các test condition

Từ từng quy tắc, tìm chức năng, trạng thái, ngoại lệ, dữ liệu biên, quyền, tích hợp, hiệu năng và mục tiêu người dùng. Ghi điều kiện theo dạng **khía cạnh cần kiểm chứng**, tránh nhồi nhiều giá trị cụ thể ngay từ bước này nếu chưa cần.

**Sản phẩm:** danh sách CT có ID, nguồn căn cứ và rủi ro.

### Bước 3 – Đánh giá rủi ro và chọn ca

Ưu tiên condition có ảnh hưởng lớn, trạng thái thường xuyên gặp, code mới thay đổi, lỗi lặp trong lịch sử hoặc oracle phức tạp. Chọn phân hoạch tương đương, giá trị biên, bảng quyết định, chuyển trạng thái hoặc tình huống đồng thời.

**Sản phẩm:** danh sách TC đại diện, không mặc định chỉ một TC cho mỗi CT.

### Bước 4 – Viết ca với oracle độc lập

Xác định precondition, dữ liệu, hành động và expected từ nguồn đã duyệt. Đặc biệt xác định **hậu trạng thái** và điểm đo đáng tin cho các giao dịch ghi dữ liệu. Không lấy giá trị hiện tại của sản phẩm làm expected nếu chính giá trị ấy đang được kiểm tra.

**Sản phẩm:** TC có thể đánh giá PASS/FAIL khi thực thi hợp lệ.

### Bước 5 – Thiết kế procedure thực thi

Quyết định thứ tự, setup/teardown, dữ liệu, quyền, môi trường, cách đồng bộ, thời hạn chờ, bằng chứng và cách xử lý khi bị chặn. Nếu test case cần chạy độc lập hoặc song song, thiết kế fixture biệt lập.

**Sản phẩm:** TP hoặc script hiện thực, gắn ID ca và điều kiện.

### Bước 6 – Chạy, ghi actual và xử lý sai lệch

Thực thi đúng build/môi trường, ghi response, trạng thái dữ liệu, timestamp và actual. Dùng PASS, FAIL, BLOCKED, INCONCLUSIVE theo định nghĩa của nhóm. Khi có FAIL, kiểm tra điều kiện và oracle, mở defect với bước tái hiện, severity/priority và evidence; không tự quy kết nguyên nhân khi chưa điều tra.

**Sản phẩm:** kết quả của test run và liên kết issue nếu có.

### Bước 7 – Rà soát truy vết và rủi ro còn lại

Cập nhật bảng CT–TC–TP, ghi những condition chưa có bằng chứng. Sau khi sửa defect, chạy lại ca gốc và regression liên quan. Khi yêu cầu thay đổi, phân tích lại tác động tới test case, fixture, script và các thủ tục đang dùng.

**Sản phẩm:** báo cáo bao phủ có phạm vi, giới hạn và quyết định tiếp theo.

## 13. Những lỗi khái niệm thường gặp khi viết tài liệu kiểm thử

| Cách viết/nhận định sai | Vấn đề | Cách sửa |
| --- | --- | --- |
| “Điều kiện kiểm thử: user đã đăng nhập, lớp có 30 người” | Đây thường là **precondition** của một ca, chưa nêu hành vi cần kiểm | CT: không vượt sức chứa; precondition: lớp có 30 người |
| “Test case: kiểm tra nút Đăng ký” | Thiếu dữ liệu, điều kiện và oracle | Nêu lớp, tài khoản, input, response và hậu trạng thái |
| “Procedure: kỳ vọng trả 409” | Chỉ là một phần oracle, chưa có thứ tự/setup/thu chứng cứ | Ghi các bước seed 30, gửi POST, kiểm tra response và DB |
| “Test chạy xong nghĩa là đã PASS” | Thực thi và phán định là hai việc khác | Chỉ PASS khi expected/actual đều thỏa |
| “Response 201 là đủ để biết dữ liệu đã lưu” | Có thể phản hồi sớm, giao dịch chưa persist | Kiểm tra trạng thái cuối theo hợp đồng |
| “Mỗi yêu cầu chỉ được một test case” | Một quy tắc có nhiều biên, quyền, trạng thái và ngoại lệ | Chọn nhiều ca cho một condition theo rủi ro |
| “Một thủ tục không thể chạy nhiều ca” | Procedure mô tả trình tự thực thi một hay nhiều ca | Tổ chức bộ regression có setup/teardown rõ |
| “Test script chính là oracle” | Script có thể tự mang defect hoặc copy logic sản phẩm | Tách nguồn expected ra khỏi implementation khi có thể |
| “Chạy lại cùng suite trên staging tức có bằng chứng production” | Cấu hình và điều kiện khác nhau | Ghi rõ môi trường/bản build; có smoke/monitoring phù hợp |
| “CT có test case rồi nghĩa là rủi ro được xử lý” | Case có thể chưa chạy, bị BLOCKED hoặc có oracle yếu | Xem kết quả, bằng chứng và residual risk |

### 13.1. Vấn đề phát sinh khi trộn ba tầng vào một danh sách bước

Một checklist “Mở trang → bấm Đăng ký → kiểm tra thành công” có thể vừa mô tả thao tác vừa ngầm giả định expected. Khi thay đổi giới hạn chỗ, nhóm không biết **điều kiện nào** đang bao phủ, **ca nào** ở biên hay **thủ tục nào** cần cập nhật. Tách tối thiểu ba lớp khái niệm giúp trao đổi giữa product, QA, dev và vận hành rõ hơn, ngay cả khi thực tế chúng được lưu trong cùng một công cụ.

## 14. Bài tập tự luyện: từ quy tắc upload đến ca và thủ tục

Giả sử hệ thống nộp bài của một trường có các yêu cầu minh họa:

**REQ-UP-01:** Học viên ACTIVE được nộp tệp PDF có dung lượng **không vượt quá 10 MiB**, tức **10.485.760 byte**. Tệp có dung lượng vượt mức phải bị từ chối và không tạo bản nộp.

**REQ-UP-02:** Khi tệp được lưu thành công, API trả **201** kèm submissionId; khi vượt dung lượng, API trả **413** theo hợp đồng của bài tập. Không được xác nhận thành công khi server chưa lưu tệp.

**REQ-UP-03:** Chỉ học viên có quyền trên bài tập mới được nộp; tài khoản INACTIVE bị từ chối bằng **403** và không có bản nộp mới.

Các thông số này là **quy tắc giả định để thực hành**, không phải hợp đồng mặc định của mọi API upload.

**Yêu cầu thực hành:**

1. Xác định **test basis** và **test item**.
2. Viết ít nhất **ba test condition** mà không trộn với tiền điều kiện cụ thể.
3. Viết **ba test case** cho dung lượng ngay dưới, đúng bằng và ngay trên giới hạn; ghi precondition, input, action và expected.
4. Viết **một test procedure** có setup, thứ tự chạy, quan sát trạng thái đã lưu và teardown.
5. Giải thích kết luận nếu API trả 413 nhưng bản nộp vẫn được lưu, và nếu staging không thể tạo được fixture ACTIVE.
6. Cho biết làm thế nào để bảo đảm các ca đo được cả điều kiện dung lượng lẫn rủi ro dữ liệu lưu không nhất quán.

### 14.1. Lời giải định hướng

**Căn cứ và đối tượng:**

- **Test basis:** REQ-UP-01/02/03, các quy tắc và mã phản hồi được nêu trong tình huống.
- **Test item:** API nhận tệp PDF của bài tập và dữ liệu bản nộp do API tạo. Bài không yêu cầu kiểm thử khả năng truy cập web của người dùng ở ví dụ này.

**Điều kiện kiểm thử:**

| Condition ID | Khía cạnh cần kiểm | Căn cứ |
| --- | --- | --- |
| CT-UP-01 | Chấp nhận/từ chối theo ranh giới kích thước 10 MiB | REQ-UP-01 |
| CT-UP-02 | Phản hồi thành công chỉ khi có bản nộp đã lưu | REQ-UP-02 |
| CT-UP-03 | Tài khoản không có quyền không được tạo bản nộp | REQ-UP-03 |
| CT-UP-04 | Khi từ chối tệp vượt giới hạn, dữ liệu vẫn không bị tạo | REQ-UP-01/02 |

**Ba ca theo biên:**

| Case ID | Precondition chung | Đầu vào | Action | Expected |
| --- | --- | ---: | --- | --- |
| **TC-UP-01** | Học viên ACTIVE đủ quyền, chưa nộp, storage thử nghiệm hoạt động | PDF hợp lệ **10.485.759 byte** | Upload tệp | 201 + submissionId; một bản nộp chứa đúng tệp được lưu |
| **TC-UP-02** | Tương tự, dữ liệu được cô lập | PDF hợp lệ **10.485.760 byte** | Upload tệp | 201 + submissionId; một bản nộp được lưu |
| **TC-UP-03** | Tương tự, chưa có bản nộp | PDF hợp lệ **10.485.761 byte** | Upload tệp | 413; không có bản nộp mới |

Trong thực tế, việc tạo **PDF hợp lệ** có kích thước byte chính xác phải được kiểm chứng bằng công cụ đọc metadata/kích thước tệp. Không nên dùng tệp rỗng rồi đổi phần mở rộng thành .pdf: đó là một tình huống kiểm thử **loại tệp** khác, có thể làm hệ thống từ chối vì nguyên nhân không liên quan đến giới hạn dung lượng.

**Thủ tục TP-UP-BOUNDARY-01** có thể gồm:

1. Ghi build, môi trường, hợp đồng API; chuẩn bị tài khoản ACTIVE và bài tập còn hiệu lực bằng dữ liệu giả.
2. Tạo ba file PDF thử có kích thước như bảng, kiểm tra số byte bằng nguồn đáng tin.
3. Với từng ca, tạo fixture độc lập hoặc bảo đảm bản nộp trước đó không làm nhiễu; xác minh precondition.
4. Upload tệp; ghi request ID, response, submissionId nếu có, và truy vấn bản nộp sau khi xử lý hoàn tất.
5. Đối chiếu expected của **từng test case** với actual; ghi PASS/FAIL/BLOCKED/INCONCLUSIVE theo quy ước đã xác định.
6. Dọn dữ liệu/tài khoản thử, liên kết log đã che thông tin nhạy cảm, ghi kết quả vào test run.

**Phán định:** nếu với TC-UP-03 API trả 413 nhưng dữ liệu vẫn được lưu, ca **FAIL** vì vi phạm hậu điều kiện “không tạo bản nộp”, dù mã HTTP đúng. Nếu không tạo được tài khoản ACTIVE, **ca bị BLOCKED** do precondition chưa đáp ứng; không được tính PASS hoặc suy ra sản phẩm sai về kích thước.

**Bao phủ bổ sung:** điều kiện dung lượng và điều kiện nhất quán bản ghi có liên hệ nhưng không đồng nghĩa. Có thể thiết kế thêm TC-UP-04 cho tình huống storage thất bại với tệp hợp lệ: API không được báo 201 khi bản nộp chưa lưu. Mã lỗi storage cụ thể cần được chốt nếu chưa có trong hợp đồng. Kết hợp các ca giúp bắt lỗi “mã phản hồi đúng nhưng trạng thái dữ liệu sai”.

## 15. Checklist dùng trước khi duyệt một bộ kiểm thử

- [ ] **Test basis** có nguồn, phiên bản và tiêu chí đáng tin? Những điểm chưa rõ đã được ghi thành câu hỏi?
- [ ] **Test item** có ranh giới rõ: hàm, API, tích hợp, hệ thống, trải nghiệm hoặc thuộc tính nào?
- [ ] **Test condition** diễn đạt điều cần kiểm, không bị nhầm với dữ liệu setup của một ca?
- [ ] Mỗi condition quan trọng đã có **ca đại diện** cho đầu vào thường gặp, biên, trường hợp âm và rủi ro liên quan?
- [ ] **Test case** có ID, nguồn căn cứ, precondition, input, action, expected, hậu điều kiện và điểm đo phù hợp?
- [ ] **Expected** dựa trên oracle độc lập và được xác định trước khi chạy?
- [ ] **Test procedure** nói rõ setup, môi trường, bản build, thứ tự chạy, đồng bộ, thu chứng cứ và teardown?
- [ ] Các ca có thể chạy độc lập khi cần điều tra; nếu phải chạy theo thứ tự, phụ thuộc được nêu công khai?
- [ ] Quyền, dữ liệu thử và môi trường an toàn, không làm lộ tài khoản hoặc thông tin nhạy cảm?
- [ ] **Kết quả thực tế** được ghi ở test run, phân biệt PASS/FAIL/BLOCKED/INCONCLUSIVE, có evidence?
- [ ] Bảng truy vết **yêu cầu → condition → case → procedure → result** phản ánh được thay đổi và rủi ro còn lại?
- [ ] Các condition có tác động cao như mất dữ liệu, vượt giới hạn hoặc truy cập trái quyền đã được kiểm chứng ở cấp độ phù hợp?
- [ ] Tỉ lệ PASS được diễn giải đúng phạm vi; các ca chưa chạy và rủi ro chưa có bằng chứng được công bố?

**Ghi nhớ:** **điều kiện kiểm thử** xác định *điều gì cần kiểm chứng* dựa trên căn cứ và rủi ro; **ca kiểm thử** đặt ra *một tình huống cụ thể với oracle và kết quả mong đợi*; **thủ tục kiểm thử** quy định *cách chuẩn bị, thực thi, quan sát và khôi phục để có kết quả đáng tin*. Chỉ khi nối được ba lớp với **lần chạy, bằng chứng và rủi ro cần quản lý**, hoạt động kiểm thử mới tạo ra kết luận có thể lặp lại, trao đổi và hành động.
