# Đặc tả, ví dụ đã duyệt và quy tắc nghiệp vụ làm căn cứ

## 1. Muốn kết luận đúng, trước hết phải biết dựa vào đâu

Một ứng dụng đặt phòng họp có quy tắc: người dùng chỉ được hủy booking của mình trước giờ họp ít nhất hai tiếng. Tester tạo booking bắt đầu lúc 10:00 và gửi yêu cầu hủy lúc 08:00. API trả lỗi. Tester cho rằng đây là defect vì đúng hai tiếng vẫn phải được hủy. Developer lại cho rằng điều kiện phải là “sớm hơn hai tiếng”, nên 08:00 đúng bằng mốc giới hạn sẽ bị từ chối. Product owner nhớ rằng quy tắc ban đầu cho phép hủy “trước giờ họp hai tiếng”, nhưng không chắc mốc bằng có được tính hay không.

Tranh luận này không thể giải quyết bằng cách nhìn code hoặc chọn cách hiểu thuận tiện. Nhóm cần tìm **căn cứ đánh giá có thẩm quyền**: đặc tả được phê duyệt, ví dụ nghiệp vụ đã duyệt và quy tắc nghiệp vụ đang có hiệu lực. Từ căn cứ đó, tester xác định kết quả kỳ vọng (expected result) và cách đánh giá kết quả thực tế.

Một test case chỉ có giá trị khi expected có lý do rõ ràng. Nếu test chạy đúng các bước nhưng expected được suy đoán, kết luận Pass/Fail vẫn có thể sai.

Trong chương **Căn cứ đánh giá** của module **VALIDATION_TESTING_FUNDAMENTALS**, bài này giúp bạn xác định và sử dụng đúng nguồn làm căn cứ cho kiểm thử. Sau bài học, bạn có thể:

1. Phân biệt test basis, test condition, expected result và test oracle.
2. Nhận diện đặc tả, ví dụ đã duyệt và quy tắc nghiệp vụ có thể dùng làm căn cứ.
3. Đánh giá nguồn căn cứ theo thẩm quyền, phiên bản, phạm vi, tính rõ ràng và tính nhất quán.
4. Kết hợp nhiều nguồn để xác định expected mà không tự ý tạo quy tắc.
5. Chuyển quy tắc và ví dụ thành decision table, state transition, boundary condition và test case.
6. Xử lý đặc tả thiếu, mơ hồ, mâu thuẫn hoặc lỗi thời.
7. Duy trì truy vết từ nguồn căn cứ tới test, kết quả, defect và quyết định.

**Tình huống xuyên suốt (giả định học tập):** hệ thống đặt phòng họp có web UI, Booking API, database và dịch vụ lịch. Các quy tắc, ID, thời gian và dữ liệu trong bài là ví dụ giảng dạy; dự án thực tế phải dùng nguồn đã được tổ chức phê duyệt.

## 2. Test basis, expected result và test oracle

### 2.1. Test basis là gì?

**Test basis (căn cứ kiểm thử/căn cứ đánh giá)** là tập hợp thông tin được dùng để xác định cần kiểm tra điều gì và kết quả nào được xem là đúng. Tùy đối tượng kiểm thử, test basis có thể gồm:

- Đặc tả yêu cầu và acceptance criteria.
- Quy tắc nghiệp vụ, chính sách và glossary.
- Ví dụ hoặc kịch bản nghiệp vụ đã được phê duyệt.
- API contract, schema, data mapping và mô hình trạng thái.
- Thiết kế, kiến trúc và quyết định kỹ thuật đã được duyệt.
- Tiêu chí chất lượng, SLA/SLO hoặc tiêu chuẩn được áp dụng.
- Hướng dẫn vận hành và cam kết của hệ thống phụ thuộc.

Test basis không nhất thiết là một tài liệu duy nhất. Điều quan trọng là xác định **nguồn nào áp dụng, phiên bản nào có hiệu lực và ai có thẩm quyền xác nhận**.

### 2.2. Expected result là gì?

**Expected result (kết quả kỳ vọng)** mô tả điều phải xảy ra khi thực hiện test trong điều kiện đã xác định. Expected có thể là:

- Giá trị trả về hoặc status code.
- Trạng thái cuối của một đối tượng.
- Một bản ghi được tạo, cập nhật hoặc không thay đổi.
- Một sự kiện được phát ra hoặc không được phát ra.
- Một hành vi UI được hiển thị.
- Một giới hạn đo được, như thời gian phản hồi hoặc tỷ lệ lỗi.
- Một kết quả định tính được đánh giá theo rubric đã thống nhất.

Expected phải bắt nguồn từ test basis. Không nên viết expected chỉ vì “hệ thống hiện tại đang làm như vậy”.

### 2.3. Test oracle là gì?

**Test oracle** là cơ chế hoặc nguồn tham chiếu dùng để quyết định actual có đáp ứng expected hay không. Oracle có thể là:

- Một giá trị cụ thể được quy định trong đặc tả.
- Một công thức hoặc quy tắc nghiệp vụ.
- Một mô hình trạng thái.
- Một decision table.
- Một hệ thống tham chiếu độc lập.
- Một thuộc tính phải luôn đúng (invariant).
- Một phép so sánh giữa các cách triển khai.
- Đánh giá của chuyên gia hoặc người dùng theo rubric.

Ví dụ, test basis nói rằng không có hai booking Confirmed chồng lấn cho cùng phòng. Oracle có thể truy vấn tất cả booking liên quan và kiểm tra invariant này sau khi gửi hai request cạnh tranh.

### 2.4. Phân biệt bốn khái niệm

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| **Test basis** | Dựa vào nguồn nào để kiểm tra? | BR-BOOK-01 và AC-BOOK-03 |
| **Test condition** | Điều kiện hoặc khía cạnh cụ thể nào cần kiểm tra? | Hủy booking đúng mốc 120 phút |
| **Expected result** | Điều gì phải xảy ra? | Yêu cầu hủy được chấp nhận và booking chuyển Cancelled |
| **Test oracle** | Dùng cách nào xác định actual có đúng không? | Đối chiếu response, booking status và audit record |

Các khái niệm liên kết với nhau nhưng không thay thế nhau. Có test condition mà chưa có expected rõ thì chưa thể kết luận Pass/Fail. Có expected nhưng không có oracle đáng tin thì kết quả có thể khó xác minh.

## 3. Đặc tả là nguồn căn cứ quan trọng

### 3.1. Các loại đặc tả thường gặp

| Loại đặc tả | Nội dung | Cách dùng trong kiểm thử |
| --- | --- | --- |
| Business requirement | Mục tiêu và nhu cầu nghiệp vụ | Xác định giá trị và phạm vi cần đạt |
| Functional requirement | Hành vi và chức năng hệ thống | Xác định input, output, quy tắc và trạng thái |
| Non-functional requirement | Hiệu năng, bảo mật, độ tin cậy, usability... | Xác định metric, điều kiện và ngưỡng |
| User story | Nhu cầu theo góc nhìn vai trò người dùng | Xác định tác vụ và lợi ích mong muốn |
| Acceptance criteria | Điều kiện chấp nhận cụ thể | Tạo expected và test condition |
| API contract | Giao diện và hành vi trao đổi dữ liệu | Kiểm tra request, response, schema và lỗi |
| Data specification | Kiểu, miền, quan hệ và quy tắc dữ liệu | Thiết kế dữ liệu hợp lệ, biên và bất hợp lệ |
| State model | Trạng thái và chuyển trạng thái | Kiểm tra chuỗi hành vi và chuyển tiếp |
| UI specification/prototype | Bố cục, nội dung và tương tác | Kiểm tra hiển thị, thao tác và thông báo |
| Quality standard/policy | Tiêu chí kỹ thuật hoặc tổ chức áp dụng | Xác định điều kiện tuân thủ và bằng chứng |

Một dự án có thể dùng tên tài liệu khác nhau. Hãy tìm nội dung và thẩm quyền thực tế, không chỉ dựa vào tiêu đề file.

### 3.2. Đặc tả phải có phạm vi áp dụng

Khi đọc một yêu cầu, hãy xác định:

- Sản phẩm, module hoặc API nào chịu ảnh hưởng?
- Vai trò người dùng nào thuộc phạm vi?
- Áp dụng cho phiên bản hoặc release nào?
- Môi trường, thiết bị, vùng địa lý hoặc tenant nào?
- Có điều kiện tiên quyết hay ngoại lệ không?
- Có phần nào bị loại trừ hoặc được xử lý bởi hệ thống khác?

Ví dụ, “Admin có thể hủy mọi booking” có thể chỉ áp dụng cho Admin của cùng tenant. Nếu không đọc phần phạm vi, tester có thể hiểu nhầm quyền Admin toàn hệ thống.

### 3.3. Đặc tả chức năng và phi chức năng

Đặc tả chức năng mô tả điều hệ thống làm. Đặc tả phi chức năng mô tả mức chất lượng hoặc ràng buộc mà hệ thống phải đáp ứng.

Ví dụ:

- **Functional:** Employee có thể tạo booking cho phòng còn trống.
- **Performance:** p95 của API tìm phòng không vượt ngưỡng được duyệt trong workload tham chiếu.
- **Security:** người dùng không có quyền không thể đọc booking của tenant khác.
- **Reliability:** booking đã Confirmed được bảo toàn theo chính sách phục hồi.
- **Accessibility:** luồng đặt phòng đáp ứng tiêu chí tiếp cận được dự án lựa chọn.

Không tự tạo ngưỡng hiệu năng hoặc tiêu chuẩn bảo mật nếu đặc tả chưa có. Hãy ghi rõ phần cần owner quyết định.

## 4. Ví dụ đã duyệt có vai trò gì?

### 4.1. Ví dụ giúp biến quy tắc trừu tượng thành trường hợp cụ thể

Một quy tắc có thể nói:

> Booking chỉ được xác nhận nếu phòng còn trống trong toàn bộ khoảng thời gian yêu cầu.

Một ví dụ đã duyệt có thể minh họa:

- Booking A: 09:00–10:00.
- Booking B: 10:00–11:00.
- Hai booking được phép cùng tồn tại vì khoảng thời gian chạm biên nhưng không chồng lấn, theo quy ước khoảng nửa mở [start, end).

Ví dụ này giúp tester, developer và product owner hiểu cách áp dụng quy tắc cho một trường hợp cụ thể.

### 4.2. Ví dụ không tự động bao phủ mọi trường hợp

Một ví dụ đã duyệt chỉ chứng minh cách xử lý của **trường hợp được mô tả** và các quy tắc được người có thẩm quyền xác nhận. Không nên suy rộng tùy tiện:

- Ví dụ hai lịch chạm biên được phép không chứng minh lịch có cùng start time được phép.
- Ví dụ booking trong cùng timezone không chứng minh chuyển đổi timezone đúng.
- Ví dụ một role Employee không chứng minh mọi role có quyền giống nhau.
- Ví dụ một request thành công không chứng minh retry hoặc request đồng thời an toàn.

Hãy kết hợp ví dụ với quy tắc tổng quát, đặc tả và điều kiện biên.

### 4.3. Ví dụ phải có trạng thái phê duyệt và nguồn

Khi dùng một ví dụ làm căn cứ, ghi rõ:

- ID hoặc tên ví dụ.
- Người/nhóm phê duyệt.
- Ngày hoặc phiên bản phê duyệt.
- Requirement/rule mà ví dụ minh họa.
- Phạm vi áp dụng.
- Các giả định và ngoại lệ.
- Trạng thái hiện tại: Draft, Approved, Superseded hoặc Rejected theo quy trình.

Ảnh chụp màn hình từ môi trường thử nghiệm không tự động là “ví dụ đã duyệt”. Nó có thể chỉ ghi lại hành vi hiện tại, kể cả khi hành vi đó là defect.

### 4.4. Golden example và dữ liệu chuẩn

Một số dự án duy trì tập ví dụ chuẩn (golden examples/reference examples), chẳng hạn:

- Input và output được phê duyệt.
- File mẫu và kết quả chuyển đổi mong đợi.
- Bản ghi dữ liệu chuẩn.
- Bộ kết quả dùng để đối chiếu báo cáo.
- Kịch bản nghiệp vụ được owner xác nhận.

Tập dữ liệu này hữu ích cho regression và kiểm thử tự động, nhưng cần quản lý version. Khi quy tắc thay đổi, ví dụ chuẩn phải được review và cập nhật cùng căn cứ.

## 5. Quy tắc nghiệp vụ là nền tảng của expected

### 5.1. Business rule mô tả điều gì?

**Quy tắc nghiệp vụ (business rule)** mô tả điều kiện, giới hạn, quyền, cách tính hoặc ràng buộc mà tổ chức yêu cầu hệ thống tuân theo.

Ví dụ trong ứng dụng đặt phòng:

- Chỉ người có quyền mới được đặt phòng.
- Một phòng không được có hai booking Confirmed chồng lấn.
- Booking phải có thời điểm kết thúc sau thời điểm bắt đầu.
- Owner có thể hủy booking trước một mốc thời gian được xác định.
- Booking bị hủy không được tính vào số chỗ đã sử dụng.
- Mỗi booking phải thuộc một tenant hợp lệ.
- Thông báo chỉ gửi sau khi booking chuyển sang trạng thái phù hợp.

Quy tắc nghiệp vụ có thể được lưu trong tài liệu, policy, bảng cấu hình, hợp đồng hoặc quyết định đã duyệt. Phải xác định nguồn chính thức.

### 5.2. Viết quy tắc theo điều kiện và kết quả

Một quy tắc rõ thường cho biết:

- **Subject:** đối tượng hoặc vai trò chịu quy tắc.
- **Condition:** điều kiện áp dụng.
- **Action/constraint:** điều được phép hoặc bị cấm.
- **Outcome:** trạng thái hoặc kết quả.
- **Exception:** ngoại lệ, nếu có.
- **Authority:** người/nguồn có thẩm quyền.

Ví dụ:

> Với booking ở trạng thái Confirmed, chỉ owner hoặc Admin thuộc cùng tenant được phép hủy; khi yêu cầu hợp lệ được chấp nhận, trạng thái chuyển sang Cancelled và không còn chiếm chỗ trong lịch phòng.

Từ quy tắc này có thể tạo test cho owner, Admin cùng tenant, Admin tenant khác, Viewer, booking đã hủy và booking không còn đủ điều kiện hủy.

### 5.3. Quy tắc về thời gian cần định nghĩa biên

Các từ như “trước”, “sau”, “trong vòng”, “ít nhất”, “không quá” dễ gây hiểu khác nhau.

| Cách diễn đạt | Câu hỏi cần chốt |
| --- | --- |
| Trước giờ họp 2 tiếng | Đúng mốc 2 tiếng có được chấp nhận không? |
| Không quá 6 booking | Giá trị 6 có hợp lệ không? |
| Sau khi xác nhận | Xác nhận ở client hay commit ở server? |
| Trong vòng 60 giây | Đo từ mốc nào đến mốc nào? |
| Ngày làm việc tiếp theo | Theo lịch nghỉ và timezone nào? |
| Hết hạn lúc 00:00 | 00:00 thuộc ngày bắt đầu hay ngày kết thúc? |

Không tự giải quyết các mơ hồ này bằng phán đoán. Ghi câu hỏi, nêu ảnh hưởng tới test và xin owner xác nhận.

### 5.4. Quy tắc phải nhất quán giữa các lớp

Một quy tắc có thể được thể hiện ở:

- UI validation.
- API validation.
- Service/domain logic.
- Database constraint.
- Scheduled job hoặc worker.
- Báo cáo và hệ thống tích hợp.

Nếu UI cho phép nhưng API từ chối, hoặc API trả thành công nhưng database không giữ invariant, nhóm cần xác định **lớp nào có thẩm quyền quyết định** và hành vi tổng thể cần đạt.

## 6. Xác định nguồn có thẩm quyền và phiên bản hiệu lực

### 6.1. Không phải tài liệu nào cũng có cùng thẩm quyền

Nguồn có thể bao gồm:

- Requirement đã được phê duyệt.
- Quyết định của business owner.
- Policy hoặc tiêu chuẩn bắt buộc.
- API contract được provider/consumer chấp nhận.
- Decision record của kiến trúc.
- Prototype hoặc mockup.
- Email, chat hoặc ghi chú cuộc họp.
- Hành vi hiện tại của phần mềm.

Các nguồn này không mặc nhiên có giá trị ngang nhau. Prototype có thể chỉ minh họa, chat có thể chứa quyết định chưa được ghi nhận, và hành vi phần mềm có thể đang sai.

### 6.2. Một thứ tự xem xét tham khảo

Tùy quy trình tổ chức, có thể ưu tiên:

1. Chính sách hoặc quy định có thẩm quyền bắt buộc áp dụng.
2. Requirement/acceptance criteria được phê duyệt cho release.
3. Business rule hoặc decision record hiện hành.
4. Contract/schema được các bên sở hữu chấp nhận.
5. Ví dụ chuẩn đã duyệt và tài liệu thiết kế liên quan.
6. Tài liệu giải thích, trao đổi hoặc ghi chú chưa chính thức.
7. Hành vi quan sát được của phiên bản hiện tại.

Đây chỉ là khung tham khảo. Nếu tổ chức có quy tắc phân cấp nguồn chính thức, phải tuân theo quy tắc đó. Khi hai nguồn có thẩm quyền mâu thuẫn, không tự chọn nguồn thuận tiện hơn.

### 6.3. Quản lý phiên bản và ngày hiệu lực

Mỗi nguồn nên có thông tin:

- ID, tên và loại tài liệu.
- Version/revision.
- Trạng thái phê duyệt.
- Ngày hiệu lực và ngày hết hiệu lực nếu có.
- Owner và người phê duyệt.
- Release hoặc phạm vi áp dụng.
- Nguồn thay thế nếu đã superseded.

Ví dụ, acceptance criteria v3 có hiệu lực từ release RC-8. Test trên RC-7 phải dùng baseline có hiệu lực cho RC-7, trừ khi có quyết định hồi tố. Không dùng tài liệu mới để đánh giá build cũ mà không ghi rõ.

### 6.4. Ghi source register

| Source ID | Loại | Version/status | Owner | Phạm vi | Dùng cho test |
| --- | --- | --- | --- | --- | --- |
| BR-BOOK-01 | Business rule | v2 / Approved | Booking PO | Quy tắc đặt phòng | Overlap, permission |
| AC-CANCEL-04 | Acceptance criteria | v3 / Approved | Product | Hủy booking | Boundary retest |
| API-CAL-02 | API contract | v2 / Active | Integration owner | Calendar API | Request/response |
| EX-BOOK-07 | Approved example | v1 / Approved | Business owner | Khoảng thời gian | Boundary examples |
| DM-BOOK-03 | Data model | v4 / Current | Data owner | Booking records | Persistence/state |

Bảng là ví dụ. Source register giúp người thực hiện biết căn cứ nào đang được dùng và tránh tham chiếu nhầm tài liệu lỗi thời.

## 7. Đánh giá chất lượng của test basis

### 7.1. Rõ ràng (clear)

Một người có chuyên môn phù hợp có thể hiểu yêu cầu theo một cách nhất quán.

Dấu hiệu chưa rõ:

- Dùng tính từ không có tiêu chí như “nhanh”, “dễ”, “an toàn”.
- Từ “trước”, “sau”, “đủ”, “hợp lệ” không có định nghĩa.
- Vai trò hoặc đối tượng không được nêu.
- Không rõ trạng thái nào là cuối cùng.

### 7.2. Đầy đủ (complete)

Căn cứ mô tả đủ thông tin cần thiết cho phạm vi kiểm tra:

- Điều kiện tiên quyết.
- Hành vi và ngoại lệ.
- Input/output.
- Vai trò và quyền.
- Trạng thái và side effect.
- Điều kiện lỗi và phục hồi quan trọng.

Không có nghĩa một tài liệu phải mô tả mọi chi tiết triển khai. Mục tiêu là đủ để hiểu và đánh giá yêu cầu.

### 7.3. Nhất quán (consistent)

Các nguồn không mâu thuẫn về cùng một quy tắc. Ví dụ business rule cho phép owner hủy đến 120 phút trước giờ họp, nhưng API contract ghi 180 phút. Đây là xung đột cần xử lý trước khi dùng làm oracle.

### 7.4. Có thể kiểm chứng (verifiable/testable)

Có thể xác định điều kiện, hành vi hoặc metric để đánh giá. Một yêu cầu định tính vẫn có thể kiểm chứng nếu có rubric, kịch bản quan sát và tiêu chí chấp nhận.

### 7.5. Có thể truy vết (traceable)

Mỗi yêu cầu quan trọng có ID và có thể liên kết tới test condition, test case, result và defect. Khi requirement đổi, nhóm xác định được test nào cần review.

### 7.6. Hiện hành và được phê duyệt (current and approved)

Nguồn phải còn hiệu lực và được người có thẩm quyền chấp nhận. Một tài liệu rất chi tiết nhưng đã bị thay thế không phải căn cứ đúng cho release hiện tại.

### 7.7. Checklist đánh giá test basis

- [ ] Nguồn và ID được xác định.
- [ ] Phiên bản và trạng thái phê duyệt rõ.
- [ ] Phạm vi áp dụng phù hợp với build/release.
- [ ] Thuật ngữ và vai trò được định nghĩa.
- [ ] Điều kiện, ngoại lệ và giá trị biên được mô tả.
- [ ] Không có mâu thuẫn chưa được giải quyết.
- [ ] Expected có thể quan sát hoặc đo.
- [ ] Owner có thể xác nhận khi cần làm rõ.
- [ ] Có liên kết tới test và evidence.
- [ ] Thay đổi được thông báo và quản lý.

## 8. Kết hợp nhiều nguồn để xác định expected

### 8.1. Ví dụ: hủy booking đúng mốc

Giả sử có ba nguồn:

- BR-BOOK-01: owner được hủy khi còn ít nhất 120 phút trước giờ bắt đầu.
- AC-CANCEL-04: yêu cầu hủy được chấp nhận nếu thời gian hiện tại không muộn hơn startAt trừ 120 phút.
- EX-CANCEL-02: booking lúc 10:00 được hủy thành công lúc 08:00.

Các nguồn này nhất quán nếu “không muộn hơn” bao gồm đúng mốc 08:00. Expected tại 08:00 là chấp nhận yêu cầu, chuyển trạng thái Cancelled và giải phóng chỗ theo quy tắc.

### 8.2. Không chỉ kiểm tra response

Một yêu cầu hủy có thể trả 200 nhưng trạng thái vẫn Confirmed. Cần kết hợp nhiều điểm quan sát:

- API response theo contract.
- Booking status trong nguồn dữ liệu có thẩm quyền.
- Audit event.
- Calendar event hoặc notification nếu thuộc phạm vi.
- Khả năng đặt lại phòng sau khi hủy.

Oracle có thể là một tập assertion chứ không phải một giá trị duy nhất.

### 8.3. Quy tắc kết hợp khi nguồn khác nhau

Khi nhiều nguồn bổ sung nhau:

1. Dùng business rule để hiểu mục tiêu.
2. Dùng acceptance criteria để xác định điều kiện cụ thể.
3. Dùng API contract để xác định giao tiếp.
4. Dùng data model/state model để xác định trạng thái và side effect.
5. Dùng approved example để kiểm tra cách diễn giải trường hợp đại diện.
6. Xác nhận các nguồn cùng version và không mâu thuẫn.

Không nên dùng API contract để thay thế quy tắc nghiệp vụ nếu contract chỉ mô tả schema và status code.

### 8.4. Khi không có một nguồn đơn lẻ đầy đủ

Có thể cần một **decision record** được owner phê duyệt để kết hợp và chốt quy tắc. Ghi rõ:

- Vấn đề cần quyết định.
- Các nguồn đang có.
- Những cách hiểu khác nhau.
- Tác động tới người dùng và test.
- Quyết định cuối cùng.
- Người phê duyệt và ngày hiệu lực.
- Requirement/test nào cần cập nhật.

## 9. Test oracle: cách biết kết quả có đúng không

### 9.1. Oracle dựa trên đặc tả

Đối chiếu actual với expected được nêu trực tiếp trong yêu cầu hoặc contract.

Ví dụ: API tạo booking hợp lệ phải trả booking ID và trạng thái theo contract.

Ưu điểm: rõ ràng khi đặc tả đầy đủ. Giới hạn: đặc tả có thể thiếu hoặc sai, và một số kết quả cần kiểm tra ngoài response.

### 9.2. Oracle dựa trên quy tắc hoặc mô hình

Dùng công thức, decision table hoặc state model để tính expected.

Ví dụ: hai khoảng thời gian [start1, end1) và [start2, end2) chồng lấn khi:

\[
start1 < end2 \quad \text{và} \quad start2 < end1
\]

Oracle này chỉ đúng nếu quy ước khoảng nửa mở [start, end) đã được phê duyệt. Nếu sản phẩm dùng quy tắc biên khác, công thức phải thay đổi.

### 9.3. Reference implementation

So sánh kết quả của SUT với một implementation tham chiếu được xem là đáng tin cậy. Ví dụ hai bộ chuyển đổi dữ liệu độc lập cùng xử lý một tập input chuẩn.

Cần lưu ý: implementation tham chiếu cũng có thể có defect hoặc dùng cùng giả định sai. Phải biết nguồn và giới hạn của nó.

### 9.4. Metamorphic testing

Khi khó biết output chính xác cho mọi input, có thể kiểm tra **quan hệ phải giữ giữa nhiều lần chạy**.

Ví dụ:

- Nếu thêm một booking ở phòng khác, kết quả tìm phòng ROOM-A không bị thay đổi ngoài quy tắc.
- Nếu đổi timezone biểu diễn nhưng giữ cùng thời điểm tuyệt đối, booking vẫn trỏ tới cùng instant.
- Nếu gửi lại cùng request với idempotency key, số booking cuối không tăng.
- Nếu mở rộng khoảng tìm kiếm, tập kết quả phải chứa các kết quả của khoảng hẹp hơn, theo semantics đã định.

Metamorphic relation cũng phải dựa trên quy tắc đã được xác nhận. Không tự tạo quan hệ chỉ vì nó có vẻ hợp lý.

### 9.5. Differential testing

Chạy cùng input qua hai implementation hoặc phiên bản rồi so sánh kết quả để tìm khác biệt. Ví dụ so sánh phiên bản parser cũ và mới trên bộ dữ liệu chuẩn.

Khác biệt không tự động chứng minh phiên bản mới sai. Cần biết phiên bản nào là reference, thay đổi nào được chủ ý và contract nào có hiệu lực.

### 9.6. Oracle định tính hoặc con người

Một số kết quả như mức dễ hiểu, chất lượng nội dung hoặc trải nghiệm người dùng cần rubric và đánh giá có cấu trúc.

Ví dụ, với thông báo “Khung giờ đã được người khác đặt”, rubric có thể kiểm tra:

- Người dùng hiểu thao tác chưa hoàn tất.
- Không hiển thị trạng thái Confirmed sai.
- Có hướng tiếp theo rõ.
- Dữ liệu đã nhập hợp lệ được giữ theo yêu cầu.

Cần xác định ai đánh giá, bối cảnh, mẫu người dùng và cách xử lý bất đồng.

### 9.7. Nhiều oracle cho một test

Với giao dịch quan trọng, nên dùng nhiều điểm kiểm tra độc lập:

- Response đúng contract.
- Database có trạng thái đúng.
- Event được phát đúng.
- External system được cập nhật.
- UI phản ánh trạng thái cuối.

Các oracle bổ sung nhau giúp phát hiện trường hợp một lớp báo thành công nhưng side effect chưa hoàn tất.

## 10. Chuyển căn cứ thành test condition và test case

### 10.1. Từ requirement đến test condition

Ví dụ business rule BR-BOOK-01: không có hai booking Confirmed chồng lấn cho cùng phòng.

Có thể phân rã thành:

- Hai booking hoàn toàn trùng nhau.
- Một booking nằm trong booking khác.
- Một booking bắt đầu trong khoảng còn lại.
- Hai booking chạm biên.
- Khoảng thời gian rỗng hoặc đảo ngược.
- Booking ở trạng thái Cancelled.
- Hai request đến đồng thời.
- Booking thuộc tenant hoặc phòng khác.

### 10.2. Equivalence partitioning

Chia input thành các nhóm được kỳ vọng xử lý tương tự.

Ví dụ số lần đặt định kỳ tối đa là 6 theo yêu cầu giả định:

- Nhóm hợp lệ: 1 đến 6.
- Nhóm không hợp lệ thấp hơn miền: 0 hoặc số âm.
- Nhóm vượt giới hạn: lớn hơn 6.
- Nhóm sai kiểu: chuỗi hoặc null nếu contract không cho phép.

Không cần test mọi số nếu các phân vùng hợp lệ và oracle đủ rõ, nhưng vẫn cần kiểm tra biên đại diện.

### 10.3. Boundary value analysis

Với giới hạn tối đa 6:

- 5: ngay dưới giới hạn.
- 6: đúng giới hạn.
- 7: ngay trên giới hạn.

Với quy tắc hủy trước ít nhất 120 phút:

- 121 phút trước.
- Đúng 120 phút trước.
- 119 phút trước.

Đây là các giá trị có khả năng bộc lộ lỗi so sánh dấu, làm tròn hoặc timezone. Expected phải theo đặc tả, không suy từ ví dụ thiếu rõ ràng.

### 10.4. Decision table

Một decision table giúp kiểm tra tổ hợp điều kiện.

Ví dụ hủy booking:

| Điều kiện | Rule A | Rule B | Rule C |
| --- | --- | --- | --- |
| Người yêu cầu là owner hoặc Admin được ủy quyền | Có | Có | Không |
| Booking đang Confirmed | Có | Có | Có |
| Còn ít nhất 120 phút | Có | Không | Có |
| Kết quả | Cho phép hủy | Từ chối theo thời hạn | Từ chối theo quyền |

Cần bổ sung trường hợp booking không còn Confirmed, role khác tenant và thời gian đúng biên nếu phạm vi yêu cầu.

### 10.5. State transition testing

Nếu booking có trạng thái Draft, Confirmed, Cancelled, Expired, hãy xác định:

- Trạng thái nguồn.
- Hành động.
- Điều kiện chuyển.
- Trạng thái đích.
- Side effect.
- Hành động không được phép.

Ví dụ, Cancelled không được chuyển lại Confirmed nếu chưa có quy tắc reactivation được phê duyệt.

## 11. Xử lý căn cứ thiếu, mơ hồ hoặc mâu thuẫn

### 11.1. Thiếu thông tin

Ví dụ yêu cầu nói “API phải phản hồi nhanh” nhưng không có metric, ngưỡng, tải hoặc điểm đo.

Hành động:

1. Ghi phần thông tin thiếu.
2. Nêu vì sao thiếu thông tin ngăn kết luận.
3. Đề xuất các lựa chọn đo, không tự biến đề xuất thành yêu cầu.
4. Xác định owner quyết định.
5. Đánh dấu test liên quan Pending Clarification.
6. Tiếp tục các test độc lập đã có căn cứ.

### 11.2. Mơ hồ

Ví dụ “trước giờ họp hai tiếng” có thể hiểu là nhỏ hơn hoặc bằng 120 phút, hoặc nhỏ hơn 120 phút.

Hãy nêu hai cách hiểu và test condition bị ảnh hưởng. Đừng để tester, developer và product owner mỗi người dùng một định nghĩa.

### 11.3. Mâu thuẫn

Ví dụ:

- Business rule: hủy được khi còn ít nhất 120 phút.
- API contract: hủy được khi còn hơn 180 phút.
- Approved example: booking 10:00 được hủy lúc 08:00.

Không tự chọn một trong ba. Ghi conflict, nguồn/version, tác động và người có thẩm quyền chốt. Trong thời gian chờ, test phụ thuộc quy tắc này chưa có oracle đáng tin.

### 11.4. Nguồn lỗi thời

Một ví dụ đã duyệt trước đây có thể không còn áp dụng sau thay đổi chính sách. Cần:

- Kiểm tra version và ngày hiệu lực.
- Tìm quyết định thay thế trong nguồn được phép của dự án.
- Xác nhận owner nếu không rõ.
- Cập nhật traceability và đánh dấu source superseded khi được giao quyền.

Không dùng hành vi production hiện tại để tự động ghi đè đặc tả; production cũng có thể đang chứa defect.

### 11.5. Ghi nhận câu hỏi làm rõ

| Trường | Nội dung |
| --- | --- |
| Clarification ID | CLAR-BOOK-01 |
| Câu hỏi | Hủy đúng 120 phút trước giờ bắt đầu có được chấp nhận không? |
| Nguồn đang có | BR-BOOK-01, AC-CANCEL-04, EX-CANCEL-02 |
| Các cách hiểu | Bao gồm mốc bằng / chỉ trước mốc |
| Ảnh hưởng | Expected và test boundary |
| Owner trả lời | Product owner |
| Trạng thái | Pending |
| Quyết định/version | Ghi sau khi được duyệt |

## 12. Ví dụ tích hợp: xác định căn cứ cho quy tắc đặt phòng

### 12.1. Bộ căn cứ giả định

- **BR-BOOK-01:** không có hai booking Confirmed chồng lấn cho cùng phòng.
- **BR-BOOK-02:** khoảng thời gian dùng quy ước [start, end).
- **AC-BOOK-03:** request đặt phòng chỉ được xác nhận khi phòng còn trống tại thời điểm commit.
- **EX-BOOK-07:** booking A 09:00–10:00 và booking B 10:00–11:00 được phép cùng tồn tại.
- **API-BOOK-02:** response thành công chứa booking ID và trạng thái Confirmed.
- **DM-BOOK-04:** mỗi booking lưu room ID, start, end, timezone và status.

Đây là nguồn giả định để thực hành. Trong dự án thật, phải kiểm tra owner, version và phê duyệt.

### 12.2. Xác định expected cho các trường hợp

| Test condition | Expected theo căn cứ |
| --- | --- |
| Booking B 10:00–11:00 sau booking A 09:00–10:00 | Cho phép vì hai khoảng chỉ chạm biên |
| Booking B 09:30–10:30 | Từ chối vì chồng lấn |
| Booking B ở phòng khác | Cho phép nếu các điều kiện khác hợp lệ |
| Booking A đã Cancelled | Không còn chiếm chỗ theo rule về trạng thái |
| Hai request đồng thời cùng phòng/giờ | Tối đa một booking Confirmed sau commit |
| API trả Confirmed nhưng DB không có booking | Sai khác giữa contract và trạng thái cuối; cần điều tra |

### 12.3. Test case mẫu

**TC-BOOK-BOUNDARY-01 — Hai booking chạm biên thời gian**

- **Test basis:** BR-BOOK-01, BR-BOOK-02, EX-BOOK-07, API-BOOK-02.
- **Precondition:** ROOM-A có booking Confirmed 09:00–10:00.
- **Input:** yêu cầu mới cho ROOM-A 10:00–11:00 cùng ngày và timezone.
- **Steps:** gửi request → đọc response → truy vấn booking mới → kiểm tra hai khoảng thời gian.
- **Expected:** request được xác nhận; hai booking có ID riêng; không có khoảng chồng lấn.
- **Oracle:** contract response và invariant không overlap trên dữ liệu cuối.
- **Evidence:** request/response, booking IDs, timestamps, status, build và test data.

### 12.4. Khi expected từ các nguồn không khớp

Giả sử API trả 409 nhưng approved example chỉ mô tả lịch chạm biên được phép. Cần kiểm tra:

- Request có đúng room ID và timezone không?
- Booking cũ có thực sự 09:00–10:00 không?
- Có booking thứ ba hoặc trạng thái ẩn không?
- API contract version có đúng không?
- Logic so sánh có dùng quy ước [start, end) không?
- Test data có được reset không?

Nếu điều kiện hợp lệ và nguồn còn hiệu lực, có căn cứ mở defect. Nếu nguồn mâu thuẫn, cần làm rõ trước khi kết luận.

## 13. Truy vết từ căn cứ tới kết quả

### 13.1. Traceability giúp trả lời câu hỏi gì?

- Yêu cầu nào chưa có test?
- Test case nào đang dựa vào nguồn nào?
- Khi business rule thay đổi, test nào cần review?
- Defect nào vi phạm requirement nào?
- Kết luận Pass/Fail có bằng chứng và build nào?
- Quyết định phát hành nào dựa trên rủi ro nào?

### 13.2. Ma trận truy vết mẫu

| Source ID | Test condition | Test case | Oracle/evidence | Result |
| --- | --- | --- | --- | --- |
| BR-BOOK-01 | Không overlap cùng phòng | TC-BOOK-OVERLAP-01 | Invariant dữ liệu cuối | Pass/Fail sau run |
| BR-BOOK-02 | Hai khoảng chạm biên | TC-BOOK-BOUNDARY-01 | Contract + dữ liệu booking | Pass/Fail sau run |
| AC-CANCEL-04 | Hủy đúng mốc 120 phút | TC-CANCEL-BOUNDARY-01 | Response + trạng thái + audit | Pass/Fail sau run |
| API-BOOK-02 | Response tạo booking | TC-BOOK-CREATE-01 | API schema/status/body | Pass/Fail sau run |
| EX-BOOK-07 | Ví dụ đã duyệt | TC-BOOK-BOUNDARY-01 | So sánh với golden example | Pass/Fail sau run |

Ma trận có thể quản lý trong test management tool, issue tracker hoặc tài liệu dự án. Cần giữ ID ổn định và liên kết tới đúng phiên bản nguồn.

### 13.3. Coverage từ test basis

Có thể đo:

- Tỷ lệ requirement có ít nhất một test liên kết.
- Tỷ lệ business rule quan trọng có test condition.
- Tỷ lệ ví dụ chuẩn được đưa vào regression.
- Tỷ lệ test đã chạy trên build mục tiêu.
- Tỷ lệ rủi ro cao có bằng chứng.
- Số nguồn mâu thuẫn hoặc pending clarification.

Các tỷ lệ cần nêu mẫu số. 100% requirement đã liên kết test không có nghĩa tất cả test đã chạy hoặc mọi rủi ro đã được kiểm soát.

## 14. Quản lý thay đổi test basis

### 14.1. Khi đặc tả thay đổi

Thay đổi requirement, business rule hoặc API contract có thể làm test cũ lỗi thời. Quy trình tham khảo:

1. Ghi source ID và version cũ/mới.
2. Xác định thay đổi về điều kiện, output, quyền hoặc side effect.
3. Xác định test case và dữ liệu phụ thuộc.
4. Đánh giá kết quả Pass cũ còn giá trị đến đâu.
5. Cập nhật expected/oracle và test case.
6. Chạy lại test mới hoặc regression phù hợp.
7. Thông báo cho người dùng kết quả và owner liên quan.

Không âm thầm sửa expected trong test script mà không cập nhật test basis. Điều đó làm mất khả năng giải thích vì sao kết quả thay đổi.

### 14.2. Khi ví dụ chuẩn được cập nhật

Một ví dụ mới có thể sửa cách hiểu trước đây. Cần biết:

- Ví dụ mới thay thế hay chỉ bổ sung?
- Có áp dụng cho tất cả trường hợp hay một ngoại lệ?
- Các test dùng ví dụ cũ cần đổi expected không?
- Ai phê duyệt và từ phiên bản nào có hiệu lực?

Giữ lịch sử để có thể giải thích kết quả của các build/release trước.

### 14.3. Khi code và đặc tả không đồng nhất

Code hiện tại là bằng chứng về implementation, không tự động là căn cứ nghiệp vụ. Nếu code làm khác yêu cầu:

- Xác nhận requirement còn hiệu lực.
- Kiểm tra có decision record thay đổi chưa được cập nhật không.
- So sánh hành vi với approved example và contract.
- Ghi deviation/defect nếu căn cứ có thẩm quyền rõ.
- Nếu thiết kế cần thay đổi, ghi quyết định và cập nhật nguồn chính thức.

Không “sửa test cho xanh” bằng cách thay expected theo code nếu chưa có quyết định nghiệp vụ/kỹ thuật có thẩm quyền.

## 15. Những sai lầm thường gặp khi sử dụng căn cứ

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Dùng hành vi hiện tại làm expected | Có thể hợp thức hóa defect | Đối chiếu đặc tả và rule có hiệu lực |
| Dùng tài liệu nháp làm căn cứ chính thức | Kết luận không được phê duyệt | Kiểm tra trạng thái và owner |
| Suy rộng một ví dụ thành quy tắc tổng quát | Bỏ sót biên và ngoại lệ | Kết hợp ví dụ với rule và test boundary |
| Không ghi version | Test dùng nhầm baseline | Gắn source version và ngày hiệu lực |
| Bỏ qua mâu thuẫn | Mỗi người đánh giá một kiểu | Ghi conflict và yêu cầu quyết định |
| Expected chỉ kiểm tra status code | Bỏ sót dữ liệu/side effect sai | Dùng oracle nhiều điểm quan sát |
| Tự đặt ngưỡng khi đặc tả thiếu | Biến ý kiến thành tiêu chí | Đề xuất và xin owner phê duyệt |
| Không cập nhật test khi rule đổi | Regression đánh giá theo quy tắc cũ | Impact analysis và version control |
| Không truy vết test tới nguồn | Khó giải thích Pass/Fail | Source ID → condition → case → result |
| Coi mọi cảnh báo là defect | Tạo issue không có căn cứ | Phân loại finding, question và defect |

## 16. Bài thực hành: xây dựng test basis cho chức năng hủy booking

### 16.1. Tình huống

Bạn nhận được các nguồn giả định:

- **BR-CANCEL-01:** owner được hủy booking trước giờ bắt đầu ít nhất 120 phút.
- **AC-CANCEL-02:** yêu cầu hủy hợp lệ làm booking chuyển sang Cancelled.
- **EX-CANCEL-03:** booking bắt đầu 10:00 được hủy lúc 08:00.
- **API-CANCEL-01:** API trả 200 khi yêu cầu được chấp nhận.
- **DM-BOOK-01:** booking có trạng thái Confirmed hoặc Cancelled.
- Một ghi chú chat chưa phê duyệt nói rằng “Admin có thể hủy mọi booking”.

**Nhiệm vụ:**

1. Phân loại nguồn nào có thể làm căn cứ và nguồn nào cần xác nhận thêm.
2. Nêu câu hỏi cần làm rõ về mốc đúng 120 phút.
3. Xác định expected cho trường hợp 08:00 nếu các nguồn đã được xác nhận nhất quán.
4. Thiết kế test case cho 121 phút, 120 phút và 119 phút trước giờ bắt đầu.
5. Xác định oracle nào cần kiểm tra ngoài HTTP 200.
6. Đề xuất cách xử lý ghi chú chat về quyền Admin.
7. Viết một clarification record nếu nguồn về quyền chưa đủ thẩm quyền.
8. Tạo traceability từ BR/AC/EX/API tới test case.
9. Nêu test nào cần chạy lại nếu business rule được đổi từ 120 thành 180 phút.

### 16.2. Gợi ý lời giải

| Test condition | Expected nếu rule “ít nhất 120 phút” được phê duyệt |
| --- | --- |
| 121 phút trước giờ bắt đầu | Cho phép hủy |
| Đúng 120 phút | Cho phép hủy |
| 119 phút | Từ chối theo quy tắc thời hạn |
| Người không phải owner | Từ chối, trừ khi có rule ủy quyền đã duyệt |
| Booking đã Cancelled | Không tạo side effect hủy lần hai ngoài quy tắc |

Oracle nên kiểm tra response, trạng thái booking cuối, audit record và side effect liên quan. Ghi chú chat chưa được phê duyệt không đủ để tự mở quyền Admin; cần owner xác nhận và cập nhật nguồn chính thức.

### 16.3. Tiêu chí tự đánh giá

Bài làm tốt khi:

- Nêu được nguồn và version.
- Phân biệt nguồn chính thức, ví dụ đã duyệt và ghi chú chưa xác nhận.
- Expected có căn cứ, bao gồm biên.
- Oracle kiểm tra đúng trạng thái cuối và side effect.
- Mâu thuẫn được ghi nhận thay vì tự giải quyết.
- Traceability cho biết test nào cần cập nhật khi rule đổi.

## 17. Mẫu hồ sơ sử dụng trong dự án

### 17.1. Source register

~~~text
Source ID:
Source type (specification / approved example / business rule / contract):
Title / location:
Version / revision:
Approval status:
Effective date / release:
Owner / approver:
Scope:
Supersedes / superseded by:
Related requirements:
Notes / limitations:
~~~

### 17.2. Test basis review

~~~text
Review ID:
Test objective:
Sources and versions:
Authority / approval checked:
Scope and applicability:
Terminology / roles:
Conditions / exceptions:
Boundary rules:
Consistency conflicts:
Missing information:
Clarification owner:
Review outcome:
~~~

### 17.3. Test oracle record

~~~text
Test ID:
Test basis IDs:
Condition:
Expected result:
Oracle type (specification / rule / model / reference / metamorphic / human):
Observation points:
Comparison method:
Pass / Fail rule:
Known limitations:
Evidence:
~~~

### 17.4. Clarification record

~~~text
Clarification ID:
Question:
Sources in conflict or missing:
Alternative interpretations:
Affected requirements / tests:
User or business impact:
Decision owner:
Decision:
Approval / effective version:
Tests to update:
~~~

## 18. Tổng kết: expected phải có nguồn và oracle phải có cách kiểm chứng

Đặc tả, ví dụ đã duyệt và quy tắc nghiệp vụ là các nguồn quan trọng để xác định hệ thống cần làm gì. Chúng tạo thành test basis; từ đó tester xác định test condition, expected result và test oracle. Khi nguồn rõ, hiện hành, có thẩm quyền và nhất quán, nhóm có thể đưa ra kết luận đáng tin cậy hơn.

Hãy giữ sáu nguyên tắc:

1. **Xác định nguồn:** biết requirement, rule, example hoặc contract nào đang được dùng.
2. **Kiểm tra thẩm quyền và version:** nguồn có được duyệt và còn hiệu lực không?
3. **Không suy rộng ví dụ:** dùng ví dụ để minh họa quy tắc, rồi kiểm tra biên và ngoại lệ.
4. **Xây oracle rõ:** xác định điểm quan sát, phương pháp so sánh và điều kiện Pass/Fail.
5. **Làm rõ mâu thuẫn:** ghi câu hỏi và chờ người có thẩm quyền quyết định.
6. **Duy trì truy vết:** liên kết source → condition → test case → evidence → result.

Một kết quả kiểm thử không chỉ cần nói “Pass” hoặc “Fail”. Nó cần trả lời **đánh giá theo căn cứ nào, phiên bản nào, bằng cách nào và trong giới hạn nào**. Đó là nền tảng để kiểm thử tạo ra bằng chứng có thể giải thích, lặp lại và sử dụng trong quyết định chất lượng.
