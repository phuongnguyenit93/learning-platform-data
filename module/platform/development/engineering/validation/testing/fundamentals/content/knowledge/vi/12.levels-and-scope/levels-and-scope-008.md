# Phân biệt phạm vi chức năng với kích thước tài nguyên của phép kiểm thử

> **Cấp độ và phạm vi** — Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Khi lập kế hoạch kiểm thử, nhóm cần trả lời hai câu hỏi khác nhau: *chúng ta sẽ kiểm tra những chức năng và hành vi nào?* và *cần bao nhiêu nguồn lực, dữ liệu, tải và thời gian để kiểm tra chúng?* Phạm vi chức năng xác định phần sản phẩm được đánh giá; kích thước tài nguyên mô tả quy mô nguồn lực và điều kiện cần để thực hiện phép kiểm thử. Phân biệt hai khía cạnh giúp lập kế hoạch thực tế, tránh nhầm lẫn giữa “đã kiểm tra nhiều” với “đã kiểm tra đúng những rủi ro quan trọng”.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **phạm vi chức năng kiểm thử (functional test scope)** và **kích thước/nhu cầu tài nguyên kiểm thử (test resource sizing)**.
2. Phân biệt phạm vi chức năng với số lượng test case, quy mô dữ liệu, tải hệ thống, công sức nhân sự, thời gian và hạ tầng.
3. Phân tích vì sao hai vòng kiểm thử có phạm vi chức năng giống nhau nhưng cần quy mô tài nguyên khác nhau.
4. Phân tích vì sao cùng một ngân sách hoặc số lượng nhân lực có thể bao phủ phạm vi chức năng khác nhau.
5. Xác định các yếu tố làm tăng công sức và tài nguyên: độ phức tạp, rủi ro, dữ liệu, môi trường, tích hợp, nền tảng, tự động hóa và hồi quy.
6. Ước lượng công việc kiểm thử theo hoạt động, năng lực và ràng buộc, đồng thời nêu rõ giả định và mức độ không chắc chắn.
7. Lập bảng liên kết phạm vi, rủi ro, phương pháp, tài nguyên và bằng chứng để theo dõi thay đổi.
8. Điều chỉnh kế hoạch khi nguồn lực không đủ mà vẫn minh bạch về phần chưa kiểm tra và rủi ro còn lại.

## 1. Tình huống mở đầu: “Kiểm thử thanh toán” cần bao nhiêu nguồn lực?

Một nhóm chuẩn bị kiểm thử tính năng thanh toán của cửa hàng trực tuyến. Người phụ trách sản phẩm nói: “Chỉ cần kiểm tra chức năng thanh toán.” Quản lý dự án hỏi: “Vậy cần hai tester trong hai ngày hay bốn tester trong một tuần?”

Hai câu hỏi đang nói về hai thứ khác nhau.

**Phạm vi chức năng** trả lời: nhóm sẽ kiểm tra những hành vi nào của thanh toán? Ví dụ: tính tổng tiền, thanh toán thành công, bị từ chối, timeout, retry, cập nhật trạng thái đơn, phân quyền và thông báo.

**Kích thước tài nguyên** trả lời: cần bao nhiêu công sức và điều kiện để thực hiện các phép kiểm tra đó? Ví dụ: số giờ phân tích và thiết kế, số người có kỹ năng phù hợp, dữ liệu giao dịch, tài khoản thử nghiệm, sandbox, môi trường, công cụ theo dõi và thời gian chạy hồi quy.

Nếu chỉ kiểm tra một luồng thẻ hợp lệ trong sandbox, nhóm có thể cần ít dữ liệu và thời gian. Nếu phải kiểm tra thêm nhiều phương thức thanh toán, nhiều khu vực, nhiều trình duyệt, giao dịch đồng thời, tải lớn và tích hợp kế toán, phạm vi hoặc độ sâu kiểm tra tăng lên; nhu cầu tài nguyên cũng có thể tăng đáng kể.

Một cách nhầm lẫn thường gặp là coi **số lượng test case** chính là phạm vi hoặc chính là công sức. Một test case đơn giản có thể chạy trong vài giây; một test case khác cần chuẩn bị dữ liệu, đồng bộ nhiều dịch vụ và phân tích log trong nhiều giờ. Ngược lại, một bộ test case lớn có thể chạy tự động nhanh trên hạ tầng sẵn có.

Bài học này giúp tách bạch ba câu hỏi:

1. **Kiểm tra phần nào?** — Phạm vi chức năng và rủi ro.
2. **Kiểm tra ở quy mô nào?** — Số biến thể, kích thước dữ liệu, số người dùng đồng thời, số nền tảng hoặc thời lượng tải.
3. **Cần nguồn lực gì?** — Nhân lực, kỹ năng, thời gian, môi trường, công cụ và chi phí.

Ba câu hỏi có liên quan, nhưng không thể dùng câu trả lời của câu này thay cho câu khác.

## 2. Phạm vi chức năng kiểm thử là gì?

**Phạm vi chức năng kiểm thử (functional test scope)** là tập hợp chức năng, quy tắc nghiệp vụ, luồng sử dụng, trạng thái, giao diện và hành vi được lựa chọn để đánh giá trong một hoạt động hoặc vòng kiểm thử.

Phạm vi thường mô tả:

- Chức năng hoặc module nào nằm trong phạm vi.
- Luồng nghiệp vụ và hành vi nào cần xác minh.
- Quy tắc, điều kiện biên, ngoại lệ và trạng thái nào cần kiểm tra.
- Vai trò người dùng và quyền nào được xem xét.
- Giao diện hoặc tích hợp nào thuộc đối tượng kiểm thử.
- Các thuộc tính chất lượng liên quan, ví dụ bảo mật, khả dụng hoặc hiệu năng.
- Phần nào ngoài phạm vi, chưa xác định hoặc chỉ kiểm tra khi có điều kiện.
- Căn cứ kiểm thử và rủi ro dùng để lựa chọn.

Phạm vi không nhất thiết chỉ là danh sách màn hình. Một chức năng có thể đi qua nhiều màn hình, API, dịch vụ và trạng thái. Chẳng hạn “hoàn tiền” bao gồm yêu cầu hoàn tiền, xác thực quyền, kiểm tra trạng thái giao dịch, gửi lệnh đến cổng thanh toán, cập nhật đơn và thông báo kết quả.

### 2.1. Phạm vi không chỉ là số chức năng

Giả sử hai nhóm cùng tuyên bố kiểm thử chức năng đăng nhập. Nhóm A chỉ kiểm tra đăng nhập thành công với tài khoản hợp lệ. Nhóm B kiểm tra thêm mật khẩu sai, tài khoản bị khóa, giới hạn thử, phiên hết hạn, đăng xuất, quyền truy cập và các tình huống khôi phục.

Cả hai đều ghi “đăng nhập” trong danh sách phạm vi, nhưng độ sâu và các điều kiện được kiểm tra khác nhau. Vì vậy, phạm vi cần mô tả **hành vi và điều kiện**, không chỉ tên tính năng.

### 2.2. Phạm vi chức năng và phạm vi kiểm thử tổng thể

Phạm vi kiểm thử tổng thể có thể rộng hơn phạm vi chức năng. Nó có thể bao gồm:

- Chức năng và luồng nghiệp vụ.
- Thuộc tính phi chức năng.
- Nền tảng, trình duyệt và thiết bị.
- Dữ liệu, vai trò và cấu hình.
- Thành phần tích hợp và phụ thuộc.
- Cấp độ kiểm thử, chẳng hạn unit, integration, system hoặc acceptance.

Do đó, khi nói “phạm vi chức năng”, cần xác định rõ đang mô tả những hành vi sản phẩm nào. Phạm vi kiểm thử tổng thể còn chỉ ra **ở điều kiện, cấp độ và thuộc tính nào** các hành vi đó được đánh giá.

## 3. Kích thước tài nguyên của phép kiểm thử là gì?

Cụm **kích thước tài nguyên kiểm thử** trong bài này được dùng theo nghĩa lập kế hoạch: quy mô nguồn lực và điều kiện cần để thiết kế, chuẩn bị, thực thi, đánh giá và báo cáo kiểm thử. Nó bao gồm nhiều chiều, không phải một con số duy nhất.

### 3.1. Nguồn lực nhân sự

- Số người tham gia.
- Kỹ năng cần có: nghiệp vụ, API, bảo mật, hiệu năng, tự động hóa, dữ liệu.
- Mức kinh nghiệm và thời gian làm quen sản phẩm.
- Sự sẵn sàng của chuyên gia, chủ sản phẩm và người vận hành.
- Năng lực xử lý song song và thời gian phối hợp.

Hai tester có thể có năng lực khác nhau. Một người có kinh nghiệm kiểm thử API và phân tích log có thể hoàn thành một số công việc nhanh hơn người chưa quen hệ thống. Tuy nhiên, không nên suy ra năng suất chỉ từ chức danh hoặc số năm kinh nghiệm.

### 3.2. Công sức và thời gian

Cần phân biệt:

- **Effort (công sức):** tổng lượng lao động, thường đo bằng giờ/ngày công.
- **Duration (thời lượng lịch):** thời gian từ lúc bắt đầu đến lúc hoàn thành, tính cả thời gian chờ và phụ thuộc.
- **Capacity (năng lực sẵn có):** số giờ làm việc thực tế mà nhóm có thể dành cho hoạt động trong một khoảng thời gian.

Ví dụ, một công việc cần 40 giờ công không nhất thiết hoàn thành trong một ngày với năm người. Có thể có phụ thuộc môi trường, cần một chuyên gia duy nhất, phải chờ dữ liệu hoặc không thể chia nhỏ công việc an toàn.

### 3.3. Dữ liệu và quy mô tải

Tùy loại kiểm thử, tài nguyên dữ liệu có thể gồm:

- Số bản ghi, tài khoản, đơn hàng hoặc giao dịch.
- Kích thước tệp và dung lượng lưu trữ.
- Số lượng biến thể dữ liệu.
- Tốc độ sinh và làm sạch dữ liệu.
- Số người dùng đồng thời hoặc tốc độ yêu cầu.
- Thời gian duy trì tải.
- Dữ liệu biên, dữ liệu lớn, dữ liệu lịch sử và dữ liệu chuyển đổi.

Đây là chiều quan trọng trong kiểm thử hiệu năng, khả năng mở rộng, di trú dữ liệu và xử lý hàng loạt. Tuy nhiên, một tập dữ liệu lớn không tự động tạo ra phạm vi chức năng rộng hơn.

### 3.4. Môi trường và hạ tầng

- Số môi trường cần sử dụng.
- Máy chủ, container, database và dịch vụ phụ thuộc.
- CPU, RAM, dung lượng lưu trữ và băng thông.
- Sandbox, mock service hoặc thiết bị thật.
- Trình duyệt, hệ điều hành và thiết bị.
- Công cụ đo, giám sát, log, trace và lưu kết quả.
- Quyền truy cập, chứng chỉ và secret thử nghiệm.

Một phép thử tải lớn có thể cần hạ tầng riêng, trong khi một review yêu cầu không cần máy chủ chạy ứng dụng. Không nên ước lượng tài nguyên chỉ từ số test case.

### 3.5. Testware và công cụ

Nguồn lực còn bao gồm:

- Test plan, test case, test procedure và checklist.
- Script, framework và test harness.
- Bộ dữ liệu seed/reset.
- Mock, stub và service virtualization.
- Pipeline và runner tự động hóa.
- Công cụ quản lý test, defect và báo cáo.
- Thời gian bảo trì testware sau thay đổi.

Tự động hóa có thể giảm công sức lặp lại khi chạy test, nhưng cần chi phí ban đầu để xây dựng, ổn định và bảo trì.

## 4. Phân biệt ba trục: phạm vi chức năng, quy mô phép thử và nguồn lực thực hiện

Để tránh nhầm lẫn, hãy dùng ba trục riêng:

| Trục | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Phạm vi chức năng** | Hành vi hoặc phần sản phẩm nào được kiểm tra? | Đăng nhập, thanh toán, hoàn tiền, phân quyền |
| **Quy mô phép thử / tải** | Kiểm tra với bao nhiêu dữ liệu, biến thể, người dùng hoặc thời lượng? | 1 triệu bản ghi; 2.000 người dùng đồng thời; chạy tải 30 phút |
| **Nguồn lực thực hiện** | Cần bao nhiêu người, công sức, môi trường và công cụ? | 2 tester, 40 giờ công, staging riêng, công cụ tạo tải |

Ba trục có thể ảnh hưởng lẫn nhau, nhưng không đồng nhất.

### 4.1. Cùng phạm vi chức năng, quy mô tải khác nhau

Hai kế hoạch cùng kiểm tra chức năng tìm kiếm sản phẩm:

- Kế hoạch A kiểm tra tìm kiếm với 100 sản phẩm và 10 người dùng đồng thời.
- Kế hoạch B kiểm tra tìm kiếm với 10 triệu sản phẩm và 5.000 người dùng đồng thời.

Phạm vi chức năng đều là tìm kiếm: nhập từ khóa, lọc và hiển thị kết quả. Nhưng quy mô dữ liệu và tải khác nhau rất lớn; B cần môi trường, công cụ, dữ liệu và công sức phân tích hiệu năng nhiều hơn.

### 4.2. Cùng nguồn lực, phạm vi chức năng khác nhau

Một nhóm có 40 giờ công để kiểm thử. Nhóm có thể:

- Dành toàn bộ thời gian kiểm tra sâu luồng thanh toán.
- Hoặc kiểm tra mức cơ bản của thanh toán, đăng nhập, giỏ hàng và đơn hàng.

Hai lựa chọn dùng cùng ngân sách công sức nhưng tạo mức bao phủ và độ sâu khác nhau. Cần chọn dựa trên rủi ro và mục tiêu, đồng thời ghi rõ phần nào chưa được kiểm tra.

### 4.3. Cùng số test case, công sức khác nhau

Một test case xác minh nhãn nút hiển thị đúng có thể chỉ cần vài giây. Một test case kiểm tra giao dịch timeout, callback đến trễ và đối soát có thể cần nhiều bước, dữ liệu, log và phối hợp.

Do đó:

- Số lượng test case không đo trực tiếp công sức.
- Số dòng checklist không đo trực tiếp độ bao phủ.
- Số giờ chạy script không phản ánh toàn bộ thời gian thiết kế, phân tích và xử lý lỗi.
- Số tester không tự cho biết năng lực hoặc thời gian hoàn thành.

## 5. Phạm vi chức năng có thể được mô tả ở nhiều cấp độ

Phạm vi nên được phân rã từ mục tiêu đến các hành vi cụ thể để có thể ước lượng và truy vết.

### 5.1. Từ mục tiêu nghiệp vụ đến chức năng

Ví dụ cửa hàng trực tuyến:

| Cấp mô tả | Nội dung |
| --- | --- |
| Mục tiêu nghiệp vụ | Khách có thể mua và nhận hàng |
| Hành trình | Tìm sản phẩm → giỏ hàng → thanh toán → theo dõi đơn |
| Chức năng | Tìm kiếm, quản lý giỏ, tính tiền, thanh toán, quản lý đơn |
| Điều kiện kiểm thử | Tìm thấy sản phẩm; tính đúng tổng; thanh toán thành công/thất bại; cập nhật trạng thái |
| Test case | Dữ liệu, tiền điều kiện, bước thực hiện, kết quả mong đợi |

Phân rã giúp tránh phạm vi quá chung chung. Một dòng “kiểm thử đặt hàng” cần được chuyển thành các luồng và điều kiện có thể đánh giá.

### 5.2. Phạm vi chức năng không đồng nhất với cấp độ kiểm thử

Cấp độ kiểm thử trả lời **kiểm tra ở mức nào của hệ thống**:

- Unit/component: một hàm hoặc thành phần.
- Integration: tương tác giữa các thành phần.
- System: hệ thống hoàn chỉnh.
- Acceptance: mức đáp ứng tiêu chí chấp nhận và nhu cầu sử dụng.

Một chức năng có thể được kiểm tra ở nhiều cấp độ. Ví dụ thanh toán:

| Chức năng | Unit/component | Integration | System | Acceptance |
| --- | --- | --- | --- | --- |
| Tính tổng tiền | Hàm tính giá và phí | Giỏ hàng gọi dịch vụ tính giá | Người dùng thấy tổng tiền khi checkout | Đại diện nghiệp vụ xác nhận quy tắc giá |
| Thanh toán | Xử lý trạng thái giao dịch | Backend trao đổi với gateway | Người mua hoàn tất luồng đặt hàng | Chủ sản phẩm xác nhận luồng đáp ứng tiêu chí |
| Phân quyền | Hàm kiểm tra quyền | API và dịch vụ danh tính | Người dùng chỉ thấy giao dịch của mình | Bên nghiệp vụ/bảo mật xác nhận quyền đúng |

Phạm vi chức năng cho biết hành vi cần đánh giá; cấp độ cho biết ranh giới hệ thống tại đó phép kiểm tra diễn ra.

### 5.3. Phạm vi chức năng và loại kiểm thử

Cùng một chức năng có thể được kiểm tra theo nhiều mục tiêu:

- Functional: hành vi có đúng quy tắc không?
- Performance: thời gian phản hồi và thông lượng có đạt mục tiêu không?
- Security: người dùng có thể truy cập hoặc thay đổi dữ liệu trái quyền không?
- Usability: người dùng có hiểu và hoàn thành tác vụ không?
- Compatibility: hành vi có ổn định trên nền tảng được hỗ trợ không?
- Reliability: hệ thống có duy trì và phục hồi hành vi đúng khi có lỗi không?

Ví dụ, chức năng đăng nhập có phạm vi chức năng là xác thực, phiên và đăng xuất; nhưng có thể cần kiểm thử hiệu năng, bảo mật, khả dụng và tương thích trên cùng chức năng đó.

## 6. Những yếu tố làm tăng nhu cầu tài nguyên

### 6.1. Độ phức tạp của nghiệp vụ

Nhiều quy tắc, trạng thái và ngoại lệ làm tăng công sức phân tích và thiết kế. Một tính năng có 3 trạng thái đơn giản có thể dễ kiểm thử hơn một quy trình có 20 trạng thái và nhiều điều kiện chuyển đổi.

### 6.2. Số lượng tích hợp và phụ thuộc

Mỗi dịch vụ bên ngoài có thể tạo thêm:

- Hợp đồng cần kiểm tra.
- Cấu hình và môi trường.
- Dữ liệu và tài khoản.
- Trạng thái lỗi và timeout.
- Phối hợp với nhà cung cấp.
- Kiểm tra tính nhất quán giữa các hệ thống.

Tương tác giữa nhiều phụ thuộc có thể làm số tình huống tăng nhanh. Không phải lúc nào cũng cần kiểm tra mọi tổ hợp; nên chọn theo rủi ro và kỹ thuật thiết kế test.

### 6.3. Số nền tảng và cấu hình

Kiểm tra trên nhiều trình duyệt, thiết bị, hệ điều hành, ngôn ngữ hoặc cấu hình có thể làm tăng số biến thể. Cần xác định ma trận hỗ trợ chính thức, sau đó ưu tiên tổ hợp đại diện thay vì tùy ý mở rộng.

### 6.4. Dữ liệu và quy mô tải

Tạo 100 bản ghi thử khác với tạo hàng triệu bản ghi có quan hệ. Kiểm tra 5 người dùng đồng thời khác với kiểm tra tải đỉnh, spike hoặc soak test trong thời gian dài.

Kích thước dữ liệu cần xét cả nội dung và chất lượng:

- Phân bố giá trị có đại diện không?
- Có bản ghi trùng, thiếu, không hợp lệ hoặc quan hệ phức tạp không?
- Có dữ liệu lịch sử và dữ liệu sau migration không?
- Có thể tạo lại và làm sạch an toàn không?
- Dữ liệu có chứa thông tin nhạy cảm không?

### 6.5. Mức độ rủi ro và độ sâu kiểm tra

Rủi ro cao thường đòi hỏi nhiều bằng chứng hơn: thêm trường hợp biên, kiểm tra âm tính, kiểm thử bảo mật, review độc lập, kiểm tra hồi quy hoặc thử nghiệm trên môi trường đại diện.

Một chức năng đơn giản nhưng liên quan tiền, dữ liệu cá nhân hoặc an toàn vẫn có thể cần nguồn lực lớn hơn một chức năng phức tạp nhưng ít tác động.

### 6.6. Mức trưởng thành của sản phẩm và testware

Nếu môi trường ổn định, dữ liệu có thể tái tạo và regression tự động đáng tin, công sức lặp lại có thể giảm. Nếu build thường xuyên hỏng, test flaky, tài liệu thiếu và môi trường không đồng nhất, nhóm phải dành thêm thời gian điều tra và chuẩn bị.

### 6.7. Thay đổi và kiểm thử hồi quy

Một thay đổi nhỏ ở thành phần dùng chung có thể ảnh hưởng nhiều chức năng. Công sức không chỉ gồm test mới mà còn:

- Phân tích ảnh hưởng.
- Chạy retest.
- Chọn regression test.
- Kiểm tra tích hợp liên quan.
- Cập nhật testware.
- Điều tra failure mới.

## 7. Ước lượng tài nguyên kiểm thử

Ước lượng là dự báo có căn cứ, không phải cam kết chính xác tuyệt đối. Cần ghi rõ giả định, mức độ không chắc chắn và những phụ thuộc có thể làm thay đổi kết quả.

### 7.1. Phân rã theo hoạt động

Một cách đơn giản là chia công việc thành các nhóm:

| Nhóm công việc | Ví dụ |
| --- | --- |
| Phân tích | Review yêu cầu, xác định điều kiện, phân tích rủi ro |
| Thiết kế | Viết test case, expected result, test data design |
| Chuẩn bị | Môi trường, tài khoản, dữ liệu, công cụ và quyền |
| Thực thi | Chạy test thủ công/tự động, thu bằng chứng |
| Điều tra | Phân tích failure, tái hiện và phối hợp debug |
| Retest/regression | Kiểm tra bản sửa và ảnh hưởng liên quan |
| Báo cáo/hoàn tất | Tổng hợp kết quả, phạm vi chưa kiểm tra và rủi ro |

Không nên chỉ ước lượng thời gian thực thi. Trong nhiều dự án, chuẩn bị, phân tích và xử lý lỗi chiếm phần đáng kể của công sức.

### 7.2. Công thức ước lượng khái quát

Có thể biểu diễn:

~~~text
Tổng effort =
  effort phân tích
+ effort thiết kế
+ effort chuẩn bị dữ liệu/môi trường
+ effort thực thi
+ effort điều tra và báo cáo defect
+ effort retest và regression
+ effort báo cáo, bàn giao
~~~

Công thức chỉ là khung phân rã. Tùy dự án, có thể thêm review, tự động hóa, kiểm tra bảo mật, hiệu năng, phối hợp nhà cung cấp và dự phòng.

### 7.3. Ước lượng theo lịch sử

Nếu nhóm có dữ liệu các vòng trước, có thể so sánh:

- Số yêu cầu và độ phức tạp.
- Số điều kiện/test case.
- Tỷ lệ test tự động và thủ công.
- Số nền tảng và phụ thuộc.
- Tỷ lệ test blocked/flaky.
- Công sức điều tra và retest.
- Thời gian chuẩn bị môi trường.

Dữ liệu lịch sử cần được chuẩn hóa. Một vòng có 100 test case đơn giản không thể so trực tiếp với vòng có 100 test case tích hợp phức tạp.

### 7.4. Ước lượng ba điểm

Với công việc có nhiều bất định, có thể dùng ba giá trị:

- **Optimistic (O):** điều kiện thuận lợi, ít trở ngại.
- **Most likely (M):** tình huống có khả năng nhất.
- **Pessimistic (P):** có phụ thuộc hoặc trở ngại đáng kể nhưng vẫn hợp lý.

Một cách tính PERT đơn giản:

\[
E = \frac{O + 4M + P}{6}
\]

Ví dụ công sức chuẩn bị môi trường:

- O = 4 giờ.
- M = 6 giờ.
- P = 14 giờ.

\[
E = \frac{4 + 4(6) + 14}{6} = 7 \text{ giờ}
\]

Con số 7 giờ là ước lượng kỳ vọng theo giả định trên, không phải bảo đảm môi trường sẽ sẵn sàng đúng 7 giờ. Nếu phụ thuộc nhà cung cấp hoặc quyền quản trị chưa rõ, cần ghi rủi ro và kế hoạch dự phòng riêng.

### 7.5. Từ effort đến duration

Giả sử một nhóm có 3 tester, mỗi người có thể dành trung bình 5 giờ làm việc tập trung mỗi ngày cho vòng kiểm thử. Tổng effort 60 giờ có thể tương ứng:

\[
\text{Duration sơ bộ} = \frac{60}{3 \times 5} = 4 \text{ ngày làm việc}
\]

Đây chỉ là phép chia năng lực đơn giản. Thời gian thực tế có thể dài hơn vì:

- Công việc có phụ thuộc tuần tự.
- Chỉ một người có chuyên môn hoặc quyền truy cập cần thiết.
- Môi trường hoặc dịch vụ bên ngoài phải chờ.
- Defect cần developer sửa rồi mới retest.
- Họp, phối hợp và công việc khác làm giảm capacity.
- Không thể chia một test suite thành các phần độc lập hoàn toàn.

Không được nhầm tổng giờ công với số ngày lịch.

## 8. Ví dụ lập kế hoạch: cùng phạm vi thanh toán, hai mức tài nguyên

### 8.1. Phạm vi chức năng đã xác định

Một vòng kiểm thử chức năng thanh toán bao gồm:

1. Tính tổng tiền và phí.
2. Thanh toán thành công.
3. Thanh toán bị từ chối.
4. Timeout và phản hồi trễ.
5. Gửi yêu cầu lặp.
6. Cập nhật trạng thái giao dịch và đơn.
7. Phân quyền xem giao dịch.

Giả sử cả hai phương án đều giữ nguyên bảy nhóm chức năng này.

### 8.2. Phương án A — kiểm tra chức năng cơ bản

- Một môi trường staging.
- Sandbox cổng thanh toán.
- Một trình duyệt được hỗ trợ chính.
- Dữ liệu đơn hàng nhỏ, có thể reset.
- Test thủ công kết hợp một số unit/contract test sẵn có.
- Không thực hiện tải lớn trong vòng này.

Phương án này có thể phù hợp cho vòng phản hồi đầu tiên nếu mục tiêu và rủi ro được giới hạn rõ. Nhưng không được kết luận hiệu năng hoặc khả năng tương thích rộng đã đạt.

### 8.3. Phương án B — kiểm tra sâu và đa điều kiện

- Nhiều trình duyệt và thiết bị theo ma trận hỗ trợ.
- Dữ liệu giao dịch lớn và có lịch sử.
- Kiểm tra timeout, callback trễ, retry và đồng thời.
- Tích hợp sandbox với nhiều cấu hình phản hồi.
- Kiểm tra bảo mật quyền truy cập.
- Kiểm tra tải cho các endpoint liên quan.
- Thu log, trace và đối soát dữ liệu.

Phương án B vẫn kiểm tra bảy nhóm chức năng nhưng quy mô điều kiện, độ sâu, tải và bằng chứng lớn hơn. Do đó cần thêm công cụ, dữ liệu, chuyên môn và thời gian.

### 8.4. So sánh

| Chiều | Phương án A | Phương án B |
| --- | --- | --- |
| Phạm vi chức năng | 7 nhóm như đã liệt kê | Cùng 7 nhóm |
| Độ sâu điều kiện | Các luồng cơ bản và một số lỗi chính | Nhiều biến thể, biên và tình huống lỗi |
| Dữ liệu | Bộ dữ liệu nhỏ | Dữ liệu lớn, nhiều trạng thái |
| Nền tảng | Một cấu hình chính | Nhiều trình duyệt/thiết bị |
| Tải | Không đo tải lớn | Có kiểm tra tải riêng |
| Nhân lực | Nhóm nhỏ | Cần kỹ năng hiệu năng/bảo mật và phối hợp |
| Kết luận được phép | Hành vi chức năng trong điều kiện đã chạy | Bằng chứng rộng hơn về hành vi, tải và nền tảng đã kiểm tra |

Cả hai có thể là kế hoạch hợp lý trong bối cảnh khác nhau. Chọn phương án nào cần dựa trên mục tiêu phát hành và rủi ro chấp nhận được.

## 9. Lập bảng liên kết phạm vi với tài nguyên

Bảng dưới đây giúp nhìn thấy từng hạng mục chức năng cần phương pháp và nguồn lực nào.

| Hạng mục chức năng | Rủi ro | Phép kiểm tra | Quy mô dữ liệu/tải | Tài nguyên cần |
| --- | --- | --- | --- | --- |
| Tính tổng tiền | Thu sai tiền | Biên giá, giảm giá, làm tròn | Bộ đơn hàng đại diện và biên | Tester nghiệp vụ, test data |
| Thanh toán thành công | Trạng thái sai | API và end-to-end | Giao dịch sandbox | Tài khoản, sandbox, log |
| Timeout/callback trễ | Trùng giao dịch hoặc lệch trạng thái | Mô phỏng lỗi, retry, đối soát | Nhiều trình tự sự kiện | Tester tích hợp, mock, trace |
| Phân quyền giao dịch | Lộ dữ liệu | Vai trò hợp lệ và trái quyền | Nhiều tài khoản/role | Chuyên môn bảo mật, dữ liệu riêng |
| Xử lý tải | Chậm hoặc từ chối yêu cầu | Load/stress/soak tùy mục tiêu | Số user, RPS, thời lượng xác định | Hạ tầng, công cụ tạo tải, chuyên gia |

Từ bảng, nhóm có thể phát hiện hạng mục chưa có tài nguyên cần thiết. Ví dụ, đã đưa kiểm tra tải vào phạm vi nhưng chưa có hạ tầng hoặc mục tiêu tải được phê duyệt. Khi đó, phải làm rõ hoặc điều chỉnh kế hoạch trước khi báo cáo kết quả.

### 9.1. Mẫu ma trận quản lý

Có thể dùng mẫu sau trong test plan hoặc công cụ quản lý:

~~~text
ID phạm vi:
Chức năng / luồng:
Căn cứ kiểm thử:
Điều kiện cần kiểm tra:
Cấp độ / loại kiểm thử:
Mức rủi ro:
Dữ liệu và quy mô:
Môi trường / nền tảng:
Nhân lực / kỹ năng:
Công cụ / hạ tầng:
Effort ước lượng:
Phụ thuộc / giả định:
Trạng thái:
Bằng chứng cần lưu:
Rủi ro còn lại:
~~~

Mẫu giúp truy vết từ phạm vi đến nguồn lực và bằng chứng. Không nhất thiết phải có một biểu mẫu riêng nếu công cụ quản lý hiện tại đã lưu đủ thông tin.

## 10. Điều chỉnh khi nguồn lực không đủ

Khi effort ước lượng vượt năng lực, nhóm cần đưa ra lựa chọn minh bạch. Có thể:

- Ưu tiên chức năng và điều kiện có rủi ro cao.
- Giảm biến thể trùng lặp bằng kỹ thuật chọn dữ liệu hoặc tổ hợp có căn cứ.
- Tự động hóa các phép kiểm tra lặp lại, ổn định.
- Dùng môi trường hoặc dữ liệu mô phỏng cho phần phụ thuộc phù hợp.
- Chia kiểm thử thành nhiều vòng.
- Bổ sung chuyên gia hoặc hạ tầng cho rủi ro quan trọng.
- Thương lượng lịch hoặc phạm vi với người có thẩm quyền.
- Ghi rõ phần chưa kiểm tra và rủi ro cần chấp nhận.

Không nên âm thầm bỏ các hạng mục quan trọng để đạt thời hạn. Nếu giảm phạm vi, cần cập nhật test plan, thông báo bên liên quan và chỉ ra bằng chứng nào sẽ không có.

### 10.1. Ưu tiên theo rủi ro

Một cách đánh giá định tính là xem:

- Khả năng failure xảy ra.
- Mức độ tác động với người dùng, tổ chức hoặc hệ thống khác.
- Khả năng phát hiện trước khi gây hậu quả.
- Mức bất định của yêu cầu hoặc thiết kế.
- Nghĩa vụ an toàn, bảo mật hoặc tuân thủ.

Ví dụ:

| Hạng mục | Hướng ưu tiên khi nguồn lực hạn chế |
| --- | --- |
| Giao dịch thu tiền trùng | Ưu tiên rất cao; kiểm tra retry, timeout và tính nhất quán |
| Người không có quyền xem giao dịch | Ưu tiên rất cao; kiểm tra role và truy cập trái phép |
| Tính sai phí vận chuyển tại ngưỡng | Ưu tiên cao; kiểm tra dưới, bằng và trên biên |
| Biểu tượng phụ lệch nhẹ | Có thể xếp sau nếu không cản trở tác vụ hoặc khả năng truy cập |

Các mức chỉ minh họa. Bối cảnh có thể làm thay đổi mức độ nghiêm trọng; ví dụ lỗi giao diện ở nút xác nhận thanh toán có thể gây hậu quả lớn hơn một lỗi trình bày thông thường.

### 10.2. Giữ sự minh bạch giữa phạm vi và năng lực

Nếu một chức năng vẫn thuộc phạm vi nhưng chưa đủ nguồn lực để kiểm tra, hãy ghi trạng thái chưa thực hiện hoặc bị chặn. Không tự chuyển nó thành “đã kiểm tra” bằng cách chạy một phép thử không đại diện.

Phân biệt:

- **Out of scope:** đã có quyết định loại khỏi vòng này.
- **Not run:** thuộc kế hoạch nhưng chưa thực hiện.
- **Blocked:** chưa thể thực hiện hoặc đánh giá do trở ngại.
- **Partially tested:** chỉ một phần điều kiện hoặc biến thể đã được kiểm tra.

Các trạng thái cần theo quy ước của nhóm. Điều quan trọng là báo cáo không che giấu khoảng trống bằng chứng.

## 11. Đo lường phạm vi và sử dụng tài nguyên

Nên theo dõi riêng **mức bao phủ chức năng** và **mức tiêu thụ tài nguyên**.

### 11.1. Chỉ báo phạm vi và bao phủ

- Số yêu cầu/luồng trong phạm vi.
- Số điều kiện kiểm thử đã xác định.
- Tỷ lệ yêu cầu có test liên kết.
- Tỷ lệ điều kiện đã thực thi.
- Các hạng mục rủi ro cao đã có bằng chứng hay chưa.
- Số hạng mục pending, blocked, not run và out of scope.

Ví dụ, nếu có 20 yêu cầu thuộc phạm vi và 18 yêu cầu có test case liên kết, requirement-to-test linkage là 18/20 = 90%. Chỉ số này nói về liên kết, không chứng minh 90% chất lượng hoặc 90% hành vi đã chạy thành công.

### 11.2. Chỉ báo tài nguyên và hiệu quả thực hiện

- Effort thực tế so với ước lượng.
- Duration thực tế so với lịch.
- Số giờ chờ môi trường hoặc phụ thuộc.
- Mức sử dụng hạ tầng và công cụ.
- Thời gian chạy bộ test.
- Công sức điều tra, retest và regression.
- Chi phí tạo và bảo trì testware.
- Tỷ lệ test bị flaky hoặc phải chạy lại.

Một vòng kiểm thử vượt effort không nhất thiết do ước lượng kém; có thể do phát hiện nhiều lỗi nghiêm trọng hoặc phụ thuộc ngoài chậm. Cần phân tích nguyên nhân thay vì chỉ nhìn chênh lệch số học.

### 11.3. Không dùng số liệu tài nguyên thay cho chất lượng

- Nhiều tester không bảo đảm phạm vi phù hợp.
- Nhiều test case không bảo đảm rủi ro quan trọng được bao phủ.
- Dữ liệu lớn không bảo đảm dữ liệu đại diện.
- Chạy test nhanh không bảo đảm test đáng tin.
- Tỷ lệ Pass cao không chứng minh sản phẩm đáp ứng mọi nhu cầu.
- Dùng ít tài nguyên không đồng nghĩa hiệu quả nếu đã bỏ sót rủi ro nghiêm trọng.

Số liệu chỉ hữu ích khi gắn với mục tiêu, định nghĩa, phạm vi và giới hạn diễn giải.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Phạm vi lớn nghĩa là cần nhiều test case.” | Có thể, nhưng độ phức tạp, mức rủi ro, tái sử dụng và tự động hóa cũng ảnh hưởng số lượng. |
| “Nhiều test case nghĩa là phạm vi rộng.” | Một chức năng có thể có hàng trăm test case; nhiều test vẫn chỉ kiểm tra một phạm vi hẹp. |
| “Cùng phạm vi thì cần cùng số tester.” | Nhu cầu phụ thuộc kỹ năng, dữ liệu, môi trường, mức độ tự động hóa và độ sâu kiểm tra. |
| “Effort 40 giờ nghĩa là một người làm trong năm ngày.” | Chỉ đúng nếu có đủ capacity, không có chờ đợi và công việc chia được theo giả định. |
| “Tăng số người luôn rút ngắn lịch.” | Công việc phụ thuộc, giao tiếp và môi trường có thể giới hạn khả năng song song. |
| “Test tải lớn làm phạm vi chức năng rộng hơn.” | Nó tăng quy mô tải/điều kiện và thuộc tính được đánh giá; không nhất thiết thêm chức năng mới. |
| “Ngoài phạm vi nghĩa là không có rủi ro.” | Rủi ro vẫn tồn tại; cần ghi rõ lý do loại trừ và kế hoạch xử lý. |
| “Tự động hóa luôn giảm tổng tài nguyên.” | Có chi phí xây dựng, bảo trì, hạ tầng và xử lý flaky test; lợi ích phụ thuộc tần suất và độ ổn định. |

## 13. Bài thực hành: lập phạm vi và ước lượng cho chức năng nhập mã giảm giá

### Bối cảnh

Website bán hàng bổ sung mã giảm giá với quy tắc đã được phê duyệt:

- Mỗi đơn hàng chỉ áp dụng một mã.
- Mã hợp lệ giảm 10% tiền hàng, tối đa 100.000 đồng.
- Mã chỉ áp dụng cho danh mục sản phẩm đủ điều kiện.
- Mã hết hạn hoặc không hợp lệ bị từ chối.
- Khi xác nhận đơn, hệ thống lưu mã và số tiền giảm.

Vòng kiểm thử có mục tiêu xác nhận chức năng trên website ở một môi trường staging. Nhóm có hai tester; dịch vụ đơn hàng và sandbox có sẵn. Chưa có môi trường tích hợp kế toán.

### Nhiệm vụ

1. Xác định phạm vi chức năng và các điều kiện kiểm thử chính.
2. Nêu ít nhất ba chiều quy mô phép thử có thể cần mở rộng.
3. Liệt kê nguồn lực cần có ngoài hai tester.
4. Phân rã effort theo hoạt động.
5. Nếu chỉ có 24 giờ công, đề xuất ưu tiên theo rủi ro và nêu phần chưa được kiểm tra.
6. Giải thích vì sao không thể kết luận chỉ từ số lượng test case.

### Gợi ý phân tích

**1. Phạm vi chức năng**

- Áp dụng mã hợp lệ.
- Tính giảm 10% và giới hạn 100.000 đồng.
- Từ chối mã hết hạn hoặc không tồn tại.
- Kiểm tra điều kiện danh mục.
- Chỉ cho một mã trên đơn.
- Lưu mã và số tiền giảm khi xác nhận.
- Kiểm tra tổng tiền và trạng thái đơn sau áp mã.

**2. Quy mô phép thử**

- Số lượng đơn và bản ghi sản phẩm.
- Số biến thể mã, thời hạn và danh mục.
- Số yêu cầu đồng thời khi nhiều người dùng áp mã cuối cùng.
- Số trình duyệt/thiết bị theo ma trận hỗ trợ.

**3. Nguồn lực**

- Hai tester.
- Chủ sản phẩm hoặc chuyên gia nghiệp vụ để xác nhận quy tắc còn thiếu.
- Developer hỗ trợ log và sửa lỗi.
- Staging, sandbox, tài khoản và dữ liệu test.
- Công cụ quản lý test/defect và log.
- Có thể cần chuyên gia hiệu năng nếu mục tiêu tải được bổ sung.

**4. Phân rã effort minh họa**

| Hoạt động | Effort giả định |
| --- | ---: |
| Phân tích yêu cầu và rủi ro | 3 giờ |
| Thiết kế test và expected result | 5 giờ |
| Chuẩn bị dữ liệu/môi trường | 3 giờ |
| Thực thi test | 7 giờ |
| Điều tra và retest dự phòng | 3 giờ |
| Regression và báo cáo | 3 giờ |
| **Tổng** | **24 giờ** |

Đây là ước lượng giả định để thực hành, không phải chuẩn cho mọi dự án. Nếu phát hiện nhiều lỗi hoặc môi trường không ổn định, effort thực tế có thể tăng.

**5. Ưu tiên khi chỉ có 24 giờ**

Ưu tiên kiểm tra giới hạn giảm tối đa, mã hết hạn, danh mục không đủ điều kiện, chỉ một mã, lưu đúng giá trị giảm và tổng tiền. Ghi rõ những phần chưa thực hiện như tải đồng thời lớn hoặc đối soát kế toán do môi trường chưa có. Không báo cáo hai phần này là đã đạt.

**6. Vì sao số test case không đủ?**

Một test case về điều kiện danh mục có thể chạy nhanh; một test về tranh chấp mã cuối cùng cần dữ liệu, nhiều phiên và phân tích trạng thái. Cùng số lượng test case nhưng effort khác nhau. Cần xem độ phức tạp, dữ liệu, phụ thuộc, môi trường và bằng chứng cần thu.

## 14. Tự kiểm tra kiến thức

**Câu 1.** Phạm vi chức năng kiểm thử trả lời câu hỏi nào?

**Đáp án:** Những chức năng, hành vi, quy tắc, luồng và điều kiện nào của sản phẩm sẽ được kiểm tra trong vòng hoặc mục tiêu xác định.

**Câu 2.** Kích thước tài nguyên kiểm thử có phải là số lượng test case không?

**Đáp án:** Không. Nó gồm công sức, thời gian, nhân lực, kỹ năng, dữ liệu, tải, môi trường, công cụ và các điều kiện cần để thực hiện kiểm thử. Số test case chỉ là một yếu tố có thể ảnh hưởng.

**Câu 3.** Hai vòng kiểm thử cùng phạm vi chức năng nhưng cần tài nguyên khác nhau có hợp lý không?

**Đáp án:** Có. Quy mô dữ liệu, tải, nền tảng, độ sâu kiểm tra, môi trường, tự động hóa và rủi ro có thể khác nhau.

**Câu 4.** Effort 60 giờ với ba tester có nghĩa chắc chắn hoàn thành trong bốn ngày không?

**Đáp án:** Không. Phép chia chỉ là ước lượng sơ bộ. Phụ thuộc, chờ môi trường, kỹ năng, công việc tuần tự và capacity thực tế có thể kéo dài lịch.

**Câu 5.** Khi thiếu nguồn lực, nhóm có nên âm thầm bỏ một hạng mục rủi ro cao không?

**Đáp án:** Không. Cần trao đổi với người có thẩm quyền, ưu tiên minh bạch, cập nhật phạm vi và ghi rõ rủi ro chưa được kiểm tra.

**Câu 6.** Kiểm thử tải với 5.000 người dùng đồng thời có nhất thiết làm phạm vi chức năng rộng hơn không?

**Đáp án:** Không nhất thiết. Nó tăng quy mô tải và mức độ đánh giá hiệu năng của các chức năng liên quan. Phạm vi chức năng có thể giữ nguyên.

**Câu 7.** Một bộ 200 test case đều Pass có đủ chứng minh toàn bộ phạm vi đã được kiểm tra không?

**Đáp án:** Không. Cần biết các test case liên kết với yêu cầu và rủi ro nào, điều kiện nào đã chạy, phần nào blocked/not run và môi trường nào được sử dụng.

## 15. Tổng kết

Phạm vi chức năng và kích thước tài nguyên kiểm thử là hai khía cạnh liên quan nhưng khác nhau:

- **Phạm vi chức năng** xác định hành vi, chức năng, quy tắc và luồng nào được đánh giá.
- **Quy mô phép thử** mô tả số lượng biến thể, kích thước dữ liệu, số người dùng, tốc độ yêu cầu và thời lượng thử.
- **Nguồn lực thực hiện** gồm nhân lực, kỹ năng, effort, duration, môi trường, hạ tầng, dữ liệu và công cụ.
- Cùng một phạm vi chức năng có thể cần tài nguyên khác nhau khi độ sâu, tải, nền tảng hoặc phụ thuộc thay đổi.
- Cùng một ngân sách có thể bao phủ những phạm vi khác nhau; nhóm cần ưu tiên theo rủi ro và minh bạch phần chưa kiểm tra.
- Ước lượng nên phân rã theo hoạt động, dùng dữ liệu lịch sử hoặc ba điểm khi phù hợp, và ghi giả định cùng bất định.
- Số lượng test case, tỷ lệ Pass hay số tester không thể tự mình chứng minh chất lượng hoặc mức bao phủ.
- Khi nguồn lực không đủ, cần điều chỉnh có kiểm soát, nêu người quyết định và ghi rủi ro còn lại.

**Nguyên tắc thực hành:** xác định rõ *kiểm tra cái gì*, *ở quy mô nào* và *cần nguồn lực gì* trước khi cam kết lịch. Khi ba câu hỏi được trả lời riêng nhưng liên kết với nhau bằng rủi ro và bằng chứng, kế hoạch kiểm thử sẽ thực tế hơn và báo cáo kết quả đáng tin cậy hơn.
