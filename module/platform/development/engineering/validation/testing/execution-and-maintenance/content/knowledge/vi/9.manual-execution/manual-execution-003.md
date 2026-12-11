# Đối chiếu kết quả mong đợi và xử lý mô tả chưa rõ

Khi thực thi kiểm thử thủ công, tester cần so sánh điều hệ thống thực sự làm với điều đã được quy định trong test case hoặc tiêu chí chấp nhận. Việc đối chiếu chỉ đáng tin cậy khi **kết quả mong đợi (expected result)** đủ rõ, **kết quả thực tế (actual result)** được quan sát và ghi lại bằng chứng, đồng thời môi trường và dữ liệu đúng với điều kiện của test. Nếu mô tả dùng những từ như “nhanh”, “hợp lệ”, “thân thiện” hoặc “hiển thị thông báo phù hợp” mà không có tiêu chí cụ thể, tester không nên tự đặt ra cách hiểu rồi kết luận pass/fail.

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, đối chiếu expected/actual là một phần của thực thi test, thu thập bằng chứng và phân tích thất bại. Khi yêu cầu hoặc mô tả chưa rõ, tester cần xác định chính xác điểm mơ hồ, tìm nguồn thông tin có thẩm quyền, ghi câu hỏi và quyết định, rồi chỉ tiếp tục đánh giá khi có đủ cơ sở. Cách làm này giúp tránh tạo defect từ kỳ vọng cá nhân và giữ kết quả kiểm thử có thể truy vết.

## 1. Expected result, actual result và test oracle

**Expected result** mô tả trạng thái hoặc hành vi mà hệ thống phải tạo ra trong điều kiện của test. Nó được xác định từ nguồn đã được thống nhất như yêu cầu, tiêu chí chấp nhận, đặc tả API, quy tắc nghiệp vụ, thiết kế được phê duyệt hoặc quyết định làm rõ đã ghi nhận.

**Actual result** là điều tester quan sát được khi thực hiện các bước trên một build, môi trường và bộ dữ liệu cụ thể. Actual cần mô tả sự kiện đã xảy ra, không phải nhận định nguyên nhân. Ví dụ: “API trả HTTP 500, response body có mã `ORDER_TOTAL_ERROR`” là mô tả quan sát; “module tính tiền bị lỗi do database” là giả thuyết cần điều tra.

**Test oracle** là nguồn hoặc cơ chế dùng để xác định kết quả nào được xem là đúng. Oracle có thể là một tiêu chí chấp nhận, công thức đã phê duyệt, hợp đồng API, trạng thái dữ liệu, quy tắc nghiệp vụ hoặc một nguồn đối chiếu độc lập. Nếu oracle không rõ hoặc mâu thuẫn, tester chưa có cơ sở vững chắc để kết luận.

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Điều kiện ban đầu | Hệ thống đang ở trạng thái nào? | Tài khoản đang hoạt động, có quyền tạo đơn. |
| Hành động | Tester thực hiện điều gì? | Gửi đơn hàng có một sản phẩm còn hàng. |
| Expected result | Theo nguồn nào, hệ thống phải làm gì? | Tạo đơn ở trạng thái `PENDING` và trả mã đơn. |
| Actual result | Điều gì đã quan sát được? | API trả `201`; response có `orderId` và `status=PENDING`. |
| Bằng chứng | Có thể kiểm tra lại kết quả bằng gì? | Response đã che dữ liệu nhạy cảm, log run và bản ghi đơn hàng trong tenant test. |
| Kết luận | Actual có đáp ứng expected không? | Pass nếu toàn bộ điều kiện đã định nghĩa đều được đáp ứng. |

Expected và actual phải được so sánh trên cùng điều kiện. Nếu expected dựa trên một phiên bản yêu cầu nhưng actual được quan sát trên build khác hoặc cấu hình khác, cần ghi rõ sự khác biệt trước khi kết luận.

## 2. Viết expected result có thể kiểm chứng

Expected result tốt mô tả điều có thể quan sát hoặc đo được. Tránh dùng mô tả chỉ thể hiện cảm nhận hoặc ý định chung.

Một expected result thường nên nêu:

- **Đối tượng:** màn hình, trường dữ liệu, API, bản ghi, thông báo hoặc hành vi nào được kiểm tra.
- **Trạng thái hoặc giá trị:** giá trị cụ thể, trạng thái, mã phản hồi hoặc điều kiện phải đúng.
- **Điều kiện áp dụng:** dữ liệu, quyền, trạng thái trước đó hoặc ngữ cảnh làm kết quả có hiệu lực.
- **Phạm vi:** kết quả cần xuất hiện ở đâu và có ảnh hưởng tới thành phần nào.
- **Giới hạn hoặc ngưỡng:** thời gian, số lượng, kích thước, định dạng hoặc sai số nếu yêu cầu có quy định.
- **Nguồn tham chiếu:** yêu cầu, tiêu chí chấp nhận, đặc tả hoặc quyết định đã phê duyệt.

Ví dụ chuyển mô tả mơ hồ thành tiêu chí kiểm chứng:

| Mô tả chưa đủ rõ | Expected result có thể kiểm chứng |
|---|---|
| “Trang tải nhanh.” | “Trong môi trường staging với bộ dữ liệu chuẩn X, thời gian từ lúc gửi request đến khi nội dung chính hiển thị không vượt quá 2 giây theo cách đo được quy định.” |
| “Thông báo lỗi phù hợp.” | “Khi email đã được đăng ký, hệ thống hiển thị thông báo `Email đã được sử dụng` cạnh trường email và không tạo tài khoản mới.” |
| “Người dùng nhập dữ liệu hợp lệ.” | “Trường số lượng chấp nhận số nguyên từ 1 đến 99; giá trị 0, số âm, số thập phân và chuỗi chữ bị từ chối theo quy tắc validation đã phê duyệt.” |
| “Tổng tiền chính xác.” | “Tổng tiền bằng tổng thành tiền từng dòng cộng phí vận chuyển và thuế, trừ chiết khấu; quy tắc làm tròn đến đơn vị tiền tệ được xác định trong đặc tả tính giá.” |
| “Người dùng chỉ xem được dữ liệu của mình.” | “Tài khoản A nhận được các bản ghi thuộc A; request đọc bản ghi thuộc tài khoản B bị từ chối theo mã phản hồi và chính sách truy cập được quy định.” |

Các con số trong cột ví dụ chỉ là mẫu minh họa, không phải tiêu chuẩn mặc định cho mọi hệ thống. Tester chỉ dùng giá trị đó khi nguồn yêu cầu hoặc người có thẩm quyền đã xác nhận.

## 3. Chuẩn bị nguồn đối chiếu trước khi chạy

Trước khi thực thi, xác định nguồn nào được dùng để quyết định expected result. Các nguồn thường gặp gồm:

1. Yêu cầu và tiêu chí chấp nhận đã được phê duyệt.
2. Đặc tả nghiệp vụ, quy tắc tính toán hoặc tài liệu thiết kế được duyệt.
3. Hợp đồng API, schema, chuẩn giao tiếp hoặc tài liệu tích hợp có phiên bản.
4. Quyết định làm rõ (clarification) được ghi nhận và liên kết với yêu cầu.
5. Test case đã được review, nếu nó truy xuất được về nguồn yêu cầu hợp lệ.

Không mặc định rằng giao diện hiện tại, hành vi của build cũ hoặc lời truyền miệng là oracle có thẩm quyền. Chúng có thể là manh mối để đặt câu hỏi, nhưng không tự động thay thế yêu cầu đã duyệt. Nếu hai nguồn được cho là có thẩm quyền mâu thuẫn, ghi nhận cả hai và yêu cầu chủ sở hữu yêu cầu hoặc người quyết định sản phẩm xác nhận nguồn áp dụng.

Lưu phiên bản hoặc liên kết nguồn cùng test result. Với yêu cầu thay đổi giữa đợt kiểm thử, ghi rõ phiên bản trước/sau và thời điểm quyết định có hiệu lực. Không cập nhật expected result âm thầm giữa các test run.

## 4. Quy trình đối chiếu expected và actual

Thực hiện theo một trình tự cố định để giảm việc kết luận dựa trên cảm giác:

1. **Xác nhận điều kiện:** kiểm tra test case, precondition, tài khoản, quyền, dữ liệu, môi trường, build và cấu hình.
2. **Đọc expected trước khi thao tác:** hiểu kết quả cần kiểm tra và nguồn tham chiếu; làm rõ thuật ngữ hoặc ngưỡng chưa xác định.
3. **Thực hiện đúng bước:** ghi nhận các thao tác thực tế, không bỏ bước hoặc thay đổi dữ liệu giữa chừng mà không ghi lại.
4. **Quan sát actual:** kiểm tra đúng lớp kết quả được nêu, ví dụ giao diện, response API, trạng thái database hoặc sự kiện phát sinh.
5. **Thu bằng chứng:** lưu ảnh, log, response, giá trị, timestamp hoặc liên kết tài nguyên với thông tin nhạy cảm đã được che.
6. **So sánh từng tiêu chí:** đối chiếu từng điều kiện expected; không dùng một kết quả đúng để bỏ qua điều kiện khác.
7. **Kết luận:** chọn trạng thái theo quy ước của nhóm và ghi lý do, bằng chứng cùng giới hạn nếu chưa thể kết luận.

Ví dụ, test tạo đơn có ba expected: response trả mã đơn, đơn được lưu với trạng thái `PENDING`, và tổng tiền khớp công thức. Nếu response đúng nhưng bản ghi không được lưu, test không pass. Cần ghi riêng từng quan sát để biết tiêu chí nào đạt và tiêu chí nào không đạt.

## 5. Đối chiếu nhiều lớp kết quả

Một thao tác có thể tạo ra nhiều kết quả ở các lớp khác nhau. Chọn đúng lớp kiểm tra theo mục tiêu test và tránh suy luận một lớp từ lớp khác.

| Lớp quan sát | Bằng chứng có thể thu | Lưu ý khi đối chiếu |
|---|---|---|
| Giao diện | Nội dung, trạng thái control, thông báo, điều hướng, screenshot | Không suy ra dữ liệu đã lưu chỉ từ thông báo thành công. |
| HTTP/API | Status code, header, response body, schema | Đối chiếu hợp đồng API; không chỉ kiểm tra mã 2xx. |
| Dữ liệu | Bản ghi, trường, quan hệ, trạng thái sau thao tác | Dùng truy vấn hoặc công cụ được phép; xác minh đúng tenant và thời điểm. |
| Sự kiện/bất đồng bộ | Message, event ID, trạng thái xử lý, correlation ID | Chờ theo điều kiện có timeout; phân biệt event chưa đến với event sai nội dung. |
| Tích hợp ngoài | Response sandbox/mock, callback, trạng thái giao dịch thử nghiệm | Ghi phiên bản mock/sandbox và correlation ID. |
| Hiệu năng | Thời gian, throughput, percentile, tài nguyên | Dùng phương pháp đo, tải và ngưỡng đã xác định; một lần đo đơn lẻ có thể không đại diện. |

Ví dụ, giao diện hiển thị “Đã lưu” nhưng API trả lỗi và database không có bản ghi. Không kết luận pass chỉ dựa vào toast message. Ngược lại, nếu yêu cầu chỉ xác minh nội dung thông báo thì không tự mở rộng kết luận sang tính toàn vẹn dữ liệu; hãy kiểm tra đúng phạm vi đã định nghĩa và ghi riêng các quan sát khác nếu chúng liên quan.

## 6. Xử lý từ ngữ định tính và mô tả chưa rõ

Các từ định tính thường gặp có thể được hiểu khác nhau giữa tester, developer và người dùng. Khi gặp chúng, xác định khía cạnh nào cần đo hoặc quan sát.

| Từ hoặc cụm từ | Câu hỏi cần làm rõ |
|---|---|
| Nhanh, chậm | Đo từ mốc nào đến mốc nào? Ngưỡng bao nhiêu? Môi trường, tải và percentile nào áp dụng? |
| Dễ dùng, thân thiện | Người dùng mục tiêu là ai? Hành động nào phải hoàn thành? Có tiêu chí usability hoặc nội dung cụ thể không? |
| Hợp lệ | Định dạng, miền giá trị, trường bắt buộc và quy tắc liên trường là gì? |
| Phù hợp, chính xác | Đối chiếu theo nguồn dữ liệu, công thức, quy tắc làm tròn hoặc tiêu chí nào? |
| Sớm, gần đây, hết hạn | Mốc thời gian, timezone, độ lệch cho phép và cách xử lý biên là gì? |
| Có thể truy cập | Vai trò nào, từ mạng nào, trên nền tảng nào và theo tiêu chuẩn nào? |
| Thông báo rõ ràng | Nội dung, vị trí, ngôn ngữ, thời điểm xuất hiện và hành vi sau khi đóng là gì? |
| Không quá nhiều | Giới hạn số lượng hoặc điều kiện nào xác định mức chấp nhận? |

Không tự chuyển các từ này thành một ngưỡng do tester lựa chọn. Có thể đề xuất cách đo để người có thẩm quyền quyết định, nhưng cần phân biệt rõ đề xuất với yêu cầu đã được chấp thuận.

## 7. Phân loại mức độ mơ hồ

Không phải mọi điểm chưa rõ đều khiến toàn bộ test run phải dừng. Hãy xác định phạm vi bị ảnh hưởng:

- **Mơ hồ không ảnh hưởng kết luận:** cách diễn đạt chưa đẹp nhưng expected vẫn có thể xác định duy nhất từ nguồn có thẩm quyền. Ghi nhận cách diễn giải và tiếp tục.
- **Mơ hồ cục bộ:** chỉ một nhánh hoặc một tiêu chí chưa rõ. Đánh dấu test hoặc phần kiểm tra liên quan cần làm rõ; tiếp tục các case độc lập.
- **Mơ hồ ảnh hưởng gate:** không biết tiêu chí nào quyết định đạt/không đạt hoặc phát hành. Escalate trước khi đưa ra kết luận cho gate đó.
- **Mâu thuẫn giữa nguồn:** hai tài liệu hoặc hai quyết định cho kết quả khác nhau. Ghi nhận phiên bản, phạm vi và yêu cầu chủ sở hữu xác nhận.
- **Thiếu điều kiện môi trường/dữ liệu:** mô tả yêu cầu rõ nhưng không thể thực thi vì endpoint, account, fixture hoặc dependency chưa sẵn sàng. Đây là vấn đề setup/blocked, không phải ambiguity của yêu cầu.

Khi một case bị ảnh hưởng, ghi rõ phần nào chưa thể đánh giá. Không đánh dấu toàn bộ suite blocked nếu các test khác không phụ thuộc vào điểm mơ hồ đó.

## 8. Cách đặt câu hỏi làm rõ hiệu quả

Một câu hỏi tốt mô tả chính xác chỗ chưa rõ và yêu cầu một quyết định có thể áp dụng vào test. Tránh gửi câu hỏi chung chung như “yêu cầu này chưa rõ, cần giải thích thêm”.

Mẫu câu hỏi:

```text
ID yêu cầu/test case:
Ngữ cảnh và điều kiện:
Nội dung hiện tại:
Điểm chưa xác định:
Các cách hiểu có thể có:
Tác động tới test/kết quả/gate:
Câu hỏi cần người có thẩm quyền quyết định:
Người xác nhận:
Quyết định và ngày hiệu lực:
Liên kết tới nguồn cập nhật:
```

Ví dụ:

```text
Test case: TC-CHECKOUT-014
Ngữ cảnh: Đơn hàng có subtotal đúng bằng ngưỡng miễn phí vận chuyển.
Nội dung hiện tại: "Đơn từ ngưỡng quy định được miễn phí vận chuyển."
Điểm chưa xác định: Chưa rõ ngưỡng được so sánh trước hay sau khi áp dụng chiết khấu.
Các cách hiểu: (A) subtotal trước chiết khấu; (B) giá trị sau chiết khấu.
Tác động: Hai cách hiểu tạo expected result khác nhau tại giá trị biên.
Câu hỏi: Giá trị nào được dùng để so sánh với ngưỡng miễn phí vận chuyển?
Người xác nhận: Product owner / chủ sở hữu quy tắc tính giá.
Quyết định: Chờ xác nhận; case này chưa đủ cơ sở kết luận.
```

Nếu có thể, đưa dữ liệu cụ thể làm ví dụ để người trả lời thấy rõ các cách hiểu dẫn đến kết quả khác nhau. Không yêu cầu người trả lời chọn giữa những phương án đã bị giới hạn nếu còn khả năng thứ ba; câu hỏi nên mở đủ để làm rõ quy tắc thực sự.

## 9. Chọn trạng thái khi chưa thể kết luận

Khi expected result chưa rõ, không ép kết quả thành pass hoặc fail. Dùng trạng thái theo quy ước của test management tool và ghi lý do.

| Trạng thái | Khi sử dụng | Cách ghi nhận |
|---|---|---|
| `Passed` | Expected đã rõ, điều kiện hợp lệ và actual đáp ứng toàn bộ tiêu chí. | Nêu bằng chứng và nguồn expected. |
| `Failed` | Expected đã rõ, test thực thi hợp lệ và actual sai khác. | Ghi expected/actual, bước tái hiện và bằng chứng. |
| `Blocked` | Không thể thực thi hoặc đánh giá do thiếu điều kiện, dependency hoặc quyết định cần thiết. | Ghi nguyên nhân, phạm vi bị chặn và người/nhóm cần hỗ trợ. |
| `Inconclusive` | Đã thực thi hoặc quan sát nhưng bằng chứng không đủ để kết luận. | Nêu điểm chưa xác định và bằng chứng còn thiếu. |
| `Not run` | Case chưa được thực thi. | Ghi lý do chưa chạy và ảnh hưởng coverage. |
| `Skipped` | Case được chủ động bỏ qua theo quyết định hoặc quy tắc đã ghi nhận. | Ghi lý do, người quyết định và phạm vi ảnh hưởng. |

Tên và ý nghĩa trạng thái có thể khác giữa các công cụ. Nhóm cần thống nhất định nghĩa. Nếu mô tả mơ hồ khiến không thể xác định expected, `Blocked` hoặc `Inconclusive` thường phù hợp hơn `Failed`; không tạo defect sản phẩm chỉ vì chưa biết hành vi đúng phải là gì.

## 10. Phân biệt ambiguity, defect và lỗi test/setup

Một sai khác quan sát được có thể xuất phát từ nhiều nguyên nhân. Cần phân loại trước khi tạo defect:

| Tình huống | Cách xử lý ban đầu |
|---|---|
| Expected rõ, actual trái với yêu cầu đã duyệt | Ghi `Failed`; tạo hoặc liên kết defect sau khi xác minh điều kiện và bằng chứng. |
| Expected chưa rõ hoặc hai nguồn mâu thuẫn | Tạo clarification/question; giữ case ở trạng thái chờ phù hợp. |
| Test steps sai hoặc dữ liệu không thỏa precondition | Sửa test/data setup và chạy lại; không gán lỗi cho sản phẩm. |
| Môi trường hoặc dependency không sẵn sàng | Ghi setup failure/blocked và điều tra môi trường. |
| Bằng chứng thiếu hoặc không đủ để xác định actual | Thu thập lại bằng chứng; dùng `Inconclusive` nếu chưa thể kết luận. |
| Actual khác với mong đợi nhưng yêu cầu vừa thay đổi | Xác minh phiên bản và ngày hiệu lực; cập nhật baseline/case theo quyết định được duyệt. |

Defect cần mô tả hành vi sai lệch so với một expected đã có căn cứ. Một câu hỏi chưa được trả lời không phải defect. Nếu clarification sau đó xác nhận hệ thống vi phạm yêu cầu, lúc đó mới có cơ sở tạo defect với quyết định làm rõ được liên kết.

## 11. Ghi nhận actual result và bằng chứng khách quan

Actual result nên ngắn, cụ thể và có thể kiểm tra lại. Tách quan sát khỏi suy đoán:

**Nên ghi:**

- “Sau khi nhấn Lưu, UI hiển thị banner `Không thể lưu thay đổi`.”
- “Request `POST /orders` trả HTTP 500 trong 430 ms; response có mã `ORDER_TOTAL_ERROR`.”
- “Bản ghi `order-test-8421-17` không xuất hiện trong tenant `qa-run-8421` sau khi API trả HTTP 201.”
- “Thông báo lỗi biến mất sau khi tải lại trang; thời điểm quan sát là 09:14:22 UTC+7.”

**Tránh ghi:**

- “Backend hỏng.”
- “Database bị lỗi.”
- “Developer làm sai.”
- “Hệ thống chạy không ổn định.”

Những câu sau là giả thuyết hoặc đánh giá chung, chưa mô tả điều đã quan sát. Nếu có giả thuyết, ghi riêng mục “nhận định ban đầu” và nêu bằng chứng cần kiểm tra.

Bằng chứng có thể gồm screenshot, video, log, request/response, record ID, trace ID, timestamp, file export hoặc kết quả truy vấn được phép. Mỗi bằng chứng nên gắn với test case, run ID, build, môi trường và dữ liệu liên quan. Che password, token, cookie, dữ liệu cá nhân thật và thông tin nhạy cảm trước khi lưu hoặc chia sẻ.

## 12. Đối chiếu giá trị, thời gian và trạng thái biên

Các sai khác nhỏ thường nằm ở giá trị biên hoặc quy tắc so sánh. Tester cần biết điều kiện dùng `>`, `>=`, `<`, `<=`, cách làm tròn và timezone trước khi kết luận.

Ví dụ ngưỡng miễn phí vận chuyển là 400.000 đồng, giả sử đặc tả đã xác nhận điều kiện `subtotal >= 400000`:

| Subtotal | Expected |
|---:|---|
| 399.999 | Có phí vận chuyển |
| 400.000 | Miễn phí vận chuyển |
| 400.001 | Miễn phí vận chuyển |

Nếu đặc tả chưa nói subtotal được tính trước hay sau chiết khấu, chưa đủ cơ sở tạo expected cho scenario có discount. Ghi câu hỏi làm rõ trước khi đánh giá case đó.

Với thời gian, ghi rõ timezone và mốc đo. “Phiên hết hạn sau 30 phút” cần làm rõ thời điểm bắt đầu tính, có tính thời gian không hoạt động hay không và cách xử lý tại đúng mốc 30 phút. Với số tiền, làm rõ đơn vị tiền tệ, số chữ số thập phân, quy tắc làm tròn và thứ tự áp dụng thuế/chiết khấu. Với trạng thái, xác định chuyển đổi hợp lệ và điều kiện chuyển đổi thay vì chỉ kiểm tra nhãn hiển thị.

## 13. Khi có nhiều kết quả hoặc hành vi bất đồng bộ

Một thao tác có thể khởi tạo xử lý nền; kết quả không xuất hiện ngay lập tức. Tester cần phân biệt “chưa xảy ra” với “không xảy ra” bằng timeout và điều kiện chờ đã định nghĩa.

Ví dụ, sau khi tạo đơn, hệ thống phát sự kiện để gửi email xác nhận. Expected có thể quy định sự kiện được ghi vào outbox ngay trong request và email được gửi trong một khoảng thời gian nhất định. Nếu yêu cầu chỉ nói “gửi email xác nhận” mà không quy định thời gian, kênh hoặc điều kiện retry, cần làm rõ các phần ảnh hưởng tới kết luận.

Khi kiểm tra bất đồng bộ:

1. Xác định sự kiện hoặc trạng thái cuối cần quan sát.
2. Xác định correlation ID hoặc khóa liên kết với hành động ban đầu.
3. Chờ bằng polling có timeout hữu hạn, không dùng một khoảng `sleep` tùy ý làm oracle.
4. Ghi thời điểm gửi request, thời điểm nhận event và trạng thái quan sát.
5. Khi hết timeout, phân biệt event chưa đến, event đến sai nội dung và consumer chưa sẵn sàng.

Không retry thao tác ghi một cách mù quáng khi chưa biết request trước đã được xử lý hay chưa. Dùng idempotency key hoặc kiểm tra trạng thái trước khi thực hiện lại để tránh tạo bản ghi hoặc giao dịch trùng.

## 14. Quy trình xử lý sau khi nhận được clarification

Khi người có thẩm quyền trả lời câu hỏi, tester cần đưa quyết định trở lại tài liệu và test run:

1. Ghi người xác nhận, thời điểm, phạm vi và liên kết quyết định.
2. Xác định quyết định áp dụng cho phiên bản hiện tại hay chỉ cho release tiếp theo.
3. Cập nhật yêu cầu, acceptance criteria hoặc test case qua quy trình quản lý thay đổi.
4. Cập nhật expected result và dữ liệu biên liên quan; không sửa chỉ ở test execution note nếu nguồn chuẩn cần thay đổi.
5. Đánh giá các case khác có dùng cùng quy tắc hay không.
6. Chạy lại case bị block/inconclusive trên build và cấu hình phù hợp.
7. Liên kết result mới với clarification ID và giữ lịch sử result cũ.
8. Cập nhật báo cáo coverage và rủi ro còn lại.

Không xóa câu hỏi hoặc result cũ sau khi đã có quyết định. Lịch sử cho biết vì sao case từng bị chặn và từ thời điểm nào expected được xác định.

## 15. Ví dụ xuyên suốt: xử lý mô tả “hiển thị thông báo phù hợp”

Giả sử test case đăng ký người dùng có bước nhập email đã tồn tại và nhấn Đăng ký. Expected result chỉ ghi: “Hệ thống hiển thị thông báo phù hợp”. Tester quan sát được thông báo chung “Không thể xử lý yêu cầu”, nhưng chưa biết đây có phải nội dung mong muốn hay không.

1. **Xác nhận điều kiện:** email đã tồn tại trong tenant test; account, endpoint và build đúng; thao tác đăng ký được thực hiện đúng bước.
2. **Tìm oracle:** acceptance criteria chỉ nói email phải duy nhất, chưa quy định nội dung thông báo hoặc vị trí hiển thị.
3. **Ghi actual:** UI hiển thị “Không thể xử lý yêu cầu”; không tạo tài khoản mới; screenshot và timestamp được lưu.
4. **Xác định phần chưa rõ:** hành vi từ chối đăng ký đã có căn cứ từ quy tắc email duy nhất, nhưng nội dung thông báo chưa có tiêu chí cụ thể.
5. **Đặt câu hỏi:** hỏi chủ sở hữu yêu cầu thông báo cần nội dung, vị trí, ngôn ngữ và thời điểm nào; đồng thời xác nhận có yêu cầu tránh tiết lộ email đã tồn tại vì lý do bảo mật hay không.
6. **Ghi trạng thái:** nếu test case coi nội dung thông báo là tiêu chí bắt buộc nhưng chưa có oracle, đánh dấu phần đó blocked/inconclusive. Các tiêu chí độc lập như không tạo tài khoản có thể được đánh giá riêng.
7. **Cập nhật quyết định:** sau khi nhận clarification, cập nhật expected, liên kết quyết định và chạy lại phần kiểm tra tương ứng.

Ví dụ này cho thấy một test có thể có tiêu chí đã xác định và tiêu chí chưa xác định. Hãy báo cáo riêng từng phần để không bỏ qua bằng chứng đã có và cũng không tự kết luận phần còn mơ hồ.

## 16. Mẫu ghi nhận expected/actual và câu hỏi làm rõ

Có thể dùng mẫu sau trong test management tool hoặc test execution sheet:

```yaml
test_case_id: "TC-ORDER-014"
test_run_id: "RUN-8421"
requirement_ref: "REQ-ORDER-008"
requirement_version: "2.3"
build: "build-rc1-109"
environment: "staging"
preconditions:
  - "Tenant qa-run-8421 đã được seed"
  - "Tài khoản có role order_operator"
action: "Tạo đơn hàng có subtotal bằng ngưỡng miễn phí vận chuyển"
expected_result:
  status: "Chờ làm rõ"
  statement: "Chưa xác định subtotal trước hay sau chiết khấu"
actual_result:
  observation: "API trả HTTP 201; phí vận chuyển là 25000 VND"
evidence:
  - "response-RUN-8421-redacted.json"
  - "order-record-reference: order-test-8421-14"
clarification:
  question_id: "CLAR-119"
  owner: "Product owner"
  status: "Open"
execution_status: "Blocked"
```

Đây là mẫu minh họa; điều chỉnh field theo công cụ của nhóm. Actual trong ví dụ không đủ để xác định pass/fail khi expected chưa được làm rõ. Không ghi dữ liệu thật hoặc secret vào YAML, spreadsheet, screenshot hay artifact.

## 17. Những sai lầm thường gặp

- **Tự diễn giải từ ngữ mơ hồ:** mỗi tester hiểu “nhanh”, “đẹp” hoặc “phù hợp” theo cách riêng, tạo kết quả không nhất quán.
- **Dùng hành vi build cũ làm expected:** sản phẩm có thể đang chứa lỗi hoặc yêu cầu đã thay đổi.
- **Chỉ kiểm tra một lớp kết quả:** toast thành công không chứng minh bản ghi đã lưu; HTTP 200 không tự chứng minh response đúng nghiệp vụ.
- **Ghi actual bằng suy đoán nguyên nhân:** kết luận “database lỗi” khi chỉ quan sát thấy HTTP 500.
- **Ép trạng thái blocked thành failed:** thiếu oracle hoặc dependency không sẵn sàng không chứng minh sản phẩm vi phạm yêu cầu.
- **Tạo defect từ câu hỏi chưa được trả lời:** defect cần sai lệch có expected hợp lệ để đối chiếu.
- **Không lưu nguồn expected:** người khác không thể xác minh vì sao kết quả được đánh giá pass/fail.
- **Bỏ qua giá trị biên:** không kiểm tra đúng bằng ngưỡng, timezone, làm tròn hoặc điều kiện chuyển trạng thái.
- **Retry thao tác ghi không kiểm tra:** có thể tạo dữ liệu hoặc giao dịch trùng và làm sai actual.
- **Cập nhật expected mà không lưu lịch sử:** mất dấu quyết định và làm các run trước khó giải thích.
- **Không tách tiêu chí rõ và tiêu chí mơ hồ:** toàn bộ case bị block dù một số phần vẫn có thể kiểm chứng độc lập.

## 18. Checklist trước khi kết luận pass/fail

**Nguồn và điều kiện**

- [ ] Expected result truy xuất được tới yêu cầu, tiêu chí chấp nhận hoặc quyết định đã duyệt.
- [ ] Phiên bản yêu cầu và build phù hợp với phạm vi test.
- [ ] Preconditions, dữ liệu, quyền, môi trường và cấu hình đã được xác nhận.
- [ ] Thuật ngữ định tính, ngưỡng và quy tắc biên đã đủ rõ.

**Thực thi và quan sát**

- [ ] Các bước được thực hiện đúng và mọi sai khác trong quá trình chạy được ghi lại.
- [ ] Actual mô tả điều quan sát được, tách biệt với giả thuyết nguyên nhân.
- [ ] Đã kiểm tra đúng lớp kết quả mà expected yêu cầu.
- [ ] Có bằng chứng gắn với test case, run ID, build và thời điểm.
- [ ] Bằng chứng đã che secret và dữ liệu nhạy cảm.

**Kết luận và theo dõi**

- [ ] Từng tiêu chí expected đã được đối chiếu riêng.
- [ ] `Passed`/`Failed` chỉ được chọn khi có đủ oracle và điều kiện hợp lệ.
- [ ] Phần chưa rõ được ghi thành câu hỏi có owner và trạng thái.
- [ ] `Blocked`, `Inconclusive`, `Skipped` hoặc `Not run` được dùng đúng quy ước.
- [ ] Defect chỉ được tạo khi có sai lệch so với expected đã xác định.
- [ ] Clarification và thay đổi expected được liên kết, giữ lịch sử và kiểm thử lại khi cần.

Kết luận kiểm thử đáng tin cậy khi expected có nguồn rõ ràng, actual dựa trên quan sát có bằng chứng và điều kiện thực thi được xác nhận. Khi mô tả chưa rõ, hãy khoanh vùng điểm mơ hồ, đặt câu hỏi cụ thể, ghi người quyết định và giữ trạng thái phù hợp cho phần chưa thể đánh giá. Quy trình này giúp tester đưa ra kết luận nhất quán, hỗ trợ xử lý defect đúng nguyên nhân và giữ lịch sử kiểm thử có thể truy vết qua các lần chạy.
