# Kiểm thử khám phá: kết hợp học, thiết kế và thực thi

## 1. Khi kịch bản có sẵn chưa trả lời hết câu hỏi

Một ứng dụng đặt phòng họp vừa bổ sung chức năng đặt phòng định kỳ. Test case đã viết kiểm tra chuỗi sáu lần vào mỗi thứ Hai, nhưng khi khám phá sản phẩm, tester thử đổi timezone của tài khoản, sửa occurrence thứ ba, rồi hủy cả chuỗi. Kết quả cho thấy giao diện hiển thị sáu lần nhưng API chỉ lưu năm occurrence; một lần hủy riêng lẻ còn làm thay đổi trạng thái của cả chuỗi.

Những tình huống này có thể chưa xuất hiện trong bộ test ban đầu vì người thiết kế chưa biết cần hỏi chúng. Nếu chỉ thực thi các bước đã viết, nhóm có thể bỏ qua những hành vi bất ngờ nhưng có ý nghĩa.

**Kiểm thử khám phá (exploratory testing)** là cách tiếp cận trong đó người kiểm thử đồng thời học về sản phẩm, thiết kế phép kiểm tra và thực thi chúng. Kết quả của một thao tác cung cấp thông tin để quyết định bước tiếp theo. Người kiểm thử liên tục cập nhật hiểu biết, giả thuyết, test idea và phạm vi quan sát trong suốt phiên làm việc.

Khám phá không có nghĩa là thao tác tùy hứng, không ghi chép hoặc không có mục tiêu. Một phiên khám phá tốt có định hướng, giới hạn, dữ liệu, cách quan sát, bằng chứng và phần tổng kết rõ ràng.

Trong chương **Tư duy thiết kế ca** của module **VALIDATION_TESTING_FUNDAMENTALS**, bài này giúp bạn sử dụng kiểm thử khám phá để phát hiện vấn đề mà kịch bản định trước có thể bỏ sót, đồng thời tạo ra test case mới từ những gì đã học.

Sau bài học, bạn có thể:

1. Giải thích cách kiểm thử khám phá kết hợp học, thiết kế và thực thi trong cùng một chu trình.
2. Phân biệt exploratory testing với kiểm thử tùy hứng và kiểm thử theo kịch bản cố định.
3. Xây dựng charter, xác định mục tiêu, phạm vi, rủi ro và timebox cho một phiên khám phá.
4. Dùng heuristic, persona, trạng thái, dữ liệu và luồng nghiệp vụ để tạo test idea.
5. Thực thi có hệ thống, quan sát kết quả và điều chỉnh hướng khám phá.
6. Ghi chép hành động, kết quả, bằng chứng, giả thuyết và câu hỏi chưa được giải quyết.
7. Phân loại finding, tái hiện defect và chuyển phát hiện thành test case lặp lại được.
8. Đánh giá coverage và giới hạn của phiên khám phá để quyết định bước kiểm tra tiếp theo.

**Tình huống xuyên suốt (giả định học tập):** ứng dụng đặt phòng họp có web UI, Booking API, database, Calendar Provider và Notification Service. Nhóm vừa triển khai đặt phòng định kỳ, chỉnh sửa occurrence và hủy chuỗi. Các quy tắc, dữ liệu và kết quả trong bài là ví dụ để học; dự án thực tế cần căn cứ theo yêu cầu đã duyệt.

## 2. Bản chất của kiểm thử khám phá

### 2.1. Học, thiết kế và thực thi diễn ra cùng nhau

Trong kiểm thử theo kịch bản, test case thường được thiết kế trước, sau đó thực thi theo bước đã định. Trong kiểm thử khám phá, ba hoạt động có vòng phản hồi liên tục:

1. **Học (learning):** tìm hiểu sản phẩm, yêu cầu, dữ liệu, giao diện, trạng thái và rủi ro.
2. **Thiết kế (test design):** tạo câu hỏi, giả thuyết, test idea, dữ liệu và điểm quan sát.
3. **Thực thi (execution):** thao tác hoặc gửi input, quan sát actual, thu thập evidence.
4. **Điều chỉnh:** dùng kết quả vừa thấy để chọn hướng tiếp theo hoặc cập nhật mô hình hiểu biết.

~~~mermaid
flowchart TD
    A["Tìm hiểu sản phẩm và test basis"] --> B["Đặt câu hỏi / giả thuyết"]
    B --> C["Thiết kế test idea và dữ liệu"]
    C --> D["Thực thi và quan sát"]
    D --> E["Ghi evidence, finding và unknown"]
    E --> F{"Thông tin mới gợi ý gì?"}
    F -->|"Điều tra sâu"| B
    F -->|"Mở rộng vùng khác"| A
    F -->|"Tạo test lặp lại"| G["Cập nhật test case / regression"]
    G --> H["Debrief và chọn bước tiếp theo"]
~~~

Chu trình này cho phép người kiểm thử thích nghi với thông tin mới. Một response bất thường có thể dẫn tới test bổ sung về retry, quyền, dữ liệu hoặc trạng thái; một kết quả đúng có thể giúp loại bỏ một giả thuyết và chuyển sang rủi ro khác.

### 2.2. Khám phá có mục tiêu

Một phiên khám phá cần trả lời:

- Ta đang tìm hiểu chức năng hoặc rủi ro nào?
- Vì sao vùng này đáng được kiểm tra?
- Điều gì được xem là hành vi đúng?
- Những điều kiện nào có thể làm hành vi thay đổi?
- Ta sẽ quan sát ở đâu?
- Khi nào dừng hoặc chuyển hướng?
- Bằng chứng nào cần lưu?

Không cần biết trước mọi test case. Nhưng cần biết **mình đang tìm câu trả lời cho câu hỏi nào**.

### 2.3. Khám phá tạo ra cả phát hiện và hiểu biết

Đầu ra của phiên không chỉ là danh sách bug. Nó còn có thể gồm:

- Mô hình nghiệp vụ được làm rõ.
- Quy tắc chưa được đặc tả.
- Rủi ro mới.
- Điều kiện biên cần test.
- Test case có thể tự động hóa.
- Vấn đề về môi trường hoặc dữ liệu.
- Câu hỏi cần product owner trả lời.
- Vùng đã kiểm tra và vùng chưa được quan sát.

Một phiên không tìm thấy defect vẫn có giá trị nếu nó giảm bất định, xác nhận giả định hoặc phát hiện khoảng trống trong test basis.

## 3. Phân biệt exploratory, ad hoc và scripted testing

### 3.1. Scripted testing

**Kiểm thử theo kịch bản (scripted testing)** dùng test case hoặc procedure đã được thiết kế tương đối đầy đủ trước khi chạy. Tester thực hiện các bước và so sánh actual với expected.

Phù hợp khi:

- Quy tắc và oracle đã rõ.
- Cần lặp lại trên nhiều build.
- Cần bằng chứng nhất quán.
- Luồng quan trọng cần regression.
- Có thể tự động hóa.

Ví dụ: tạo booking với input đã xác định, kiểm tra response và trạng thái cuối theo test case TC-BOOK-001.

### 3.2. Ad hoc testing

**Kiểm thử tùy hứng (ad hoc testing)** thường là thao tác không có cấu trúc hoặc hồ sơ rõ ràng. Nó có thể phát hiện vấn đề bất ngờ, nhưng khó biết đã kiểm tra gì, vì sao chọn thao tác và làm sao tái hiện.

Ad hoc có thể hữu ích như một hành động nhanh trong lúc điều tra, nhưng nếu không ghi lại mục tiêu, điều kiện và kết quả thì bằng chứng thường yếu.

### 3.3. Exploratory testing

Exploratory testing có thể linh hoạt như ad hoc nhưng vẫn giữ kỷ luật:

- Có charter hoặc mục tiêu.
- Có timebox và phạm vi.
- Có hiểu biết về test basis và rủi ro.
- Test idea được điều chỉnh theo quan sát.
- Có ghi chép và evidence.
- Có debrief và follow-up.

### 3.4. So sánh

| Góc nhìn | Scripted | Ad hoc | Exploratory |
| --- | --- | --- | --- |
| Mục tiêu | Được xác định trước | Có thể mơ hồ | Xác định bằng charter/câu hỏi |
| Thiết kế test | Chủ yếu trước khi chạy | Tùy thời điểm | Liên tục trong phiên |
| Thực thi | Theo bước định trước | Tự do | Có định hướng và thích nghi |
| Ghi chép | Test case/result | Thường ít hoặc không đầy đủ | Session notes, evidence, finding |
| Thích nghi | Có thể cần sửa test | Cao nhưng thiếu cấu trúc | Cao, có chủ đích |
| Tái hiện | Thường rõ | Có thể khó | Có thể tái hiện nhờ ghi lại |
| Đầu ra | Pass/Fail, defect | Quan sát rời rạc | Finding, insight, risk, test mới |

Các cách tiếp cận có thể bổ sung nhau. Exploratory testing không thay thế toàn bộ scripted testing; những hành vi quan trọng và lặp lại cần được chuyển thành test case có thể tái chạy.

## 4. Chuẩn bị một phiên khám phá

### 4.1. Xác định mục tiêu và rủi ro

Bắt đầu bằng câu hỏi: điều gì có thể gây thiệt hại nếu hoạt động sai?

Ví dụ với đặt phòng định kỳ:

- Có thể tạo booking thiếu hoặc thừa.
- Có thể tạo hai lịch chồng lấn.
- Có thể hủy nhầm cả chuỗi khi chỉ muốn hủy một lần.
- Có thể lệch ngày do timezone.
- Có thể gửi thông báo trùng.
- Có thể đồng bộ Calendar không đầy đủ.
- Có thể cho phép role không đủ quyền chỉnh sửa.

Ưu tiên vùng có tác động lớn, logic phức tạp, nhiều trạng thái hoặc lịch sử defect.

### 4.2. Viết charter

**Charter** là mô tả ngắn về mục tiêu và hướng khám phá của phiên. Một charter tốt không cần liệt kê từng thao tác, nhưng phải đủ rõ để giữ trọng tâm.

Ví dụ:

> Khám phá chức năng chỉnh sửa một occurrence trong chuỗi đặt phòng định kỳ, tập trung vào tính nhất quán giữa chuỗi và occurrence, quyền chỉnh sửa, timezone và side effect tới Calendar/Notification.

Charter có thể có:

- **Explore:** đối tượng hoặc chức năng cần khám phá.
- **With:** dữ liệu, role, thiết bị hoặc công cụ.
- **To discover:** rủi ro, hành vi hoặc câu hỏi cần tìm hiểu.
- **Constraints:** môi trường, quyền, dữ liệu và giới hạn an toàn.
- **Timebox:** thời gian dành cho phiên.
- **Evidence:** loại bằng chứng cần thu.

### 4.3. Ví dụ charter có cấu trúc

~~~text
Charter ID: CH-RECURRENCE-EDIT-01
Explore: Chỉnh sửa một occurrence trong chuỗi booking
With: Employee owner, Admin, chuỗi 6 occurrence, staging build RC-8
To discover: Phạm vi thay đổi, tính nhất quán dữ liệu, quyền và side effect
Constraints: Tenant test riêng; không gửi notification thật
Timebox: 60 phút
Evidence: Series ID, occurrence IDs, request/response, audit, event log
~~~

Charter là la bàn, không phải danh sách bước cứng. Nếu phát hiện một rủi ro quan trọng liên quan trực tiếp, có thể điều chỉnh hướng nhưng cần ghi lý do.

### 4.4. Entry criteria

Trước khi bắt đầu, kiểm tra:

- Build và phiên bản đã xác định.
- Môi trường truy cập được.
- Test account/role phù hợp.
- Dữ liệu ban đầu đã biết.
- Test basis và các quy tắc quan trọng đã có.
- Công cụ quan sát sẵn sàng.
- Có quyền thực hiện các thao tác dự kiến.
- Giới hạn với dữ liệu, notification và external system được hiểu rõ.

Nếu thiếu điều kiện cần thiết, ghi Blocked hoặc điều chỉnh charter. Không tạo dữ liệu thật hay tác động tới người dùng ngoài phạm vi được phép.

## 5. Xây dựng mô hình hiểu biết trước khi khám phá

### 5.1. Product model

Một **product model** là cách tester tổ chức hiểu biết về sản phẩm để tạo test idea. Có thể mô hình hóa theo nhiều góc nhìn:

- **Structure:** màn hình, module, API, service và dependency.
- **Function:** chức năng và tác vụ người dùng.
- **Data:** entity, quan hệ, kiểu và miền giá trị.
- **State:** trạng thái và chuyển trạng thái.
- **User:** vai trò, mục tiêu, kinh nghiệm và quyền.
- **Environment:** browser, device, network, locale và cấu hình.
- **Time:** lịch, timeout, expiry, timezone và concurrency.
- **Risk:** hậu quả, khả năng xảy ra và khả năng phát hiện.

Không cần xây sơ đồ đầy đủ trước mỗi phiên. Chỉ cần một mô hình đủ để thấy câu hỏi và vùng chưa biết.

### 5.2. Ví dụ state model cho recurrence

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Confirmed: Tạo chuỗi hợp lệ
    Confirmed --> PartiallyCancelled: Hủy một occurrence
    Confirmed --> Cancelled: Hủy toàn chuỗi
    PartiallyCancelled --> PartiallyCancelled: Hủy occurrence khác
    PartiallyCancelled --> Cancelled: Hủy phần còn lại
    Confirmed --> Completed: Các occurrence đã qua
~~~

Mô hình chỉ là giả định để sinh test idea. Nếu sản phẩm dùng trạng thái khác, phải theo state model được duyệt. Tester có thể khám phá:

- Hủy occurrence cuối cùng thì series còn trạng thái nào?
- Sửa một occurrence có tạo version mới không?
- Series bị hủy có cho phép khôi phục không?
- Khi một occurrence đã qua, có thể chỉnh sửa không?
- Nếu hai người cùng sửa, trạng thái cuối ra sao?

### 5.3. Flow model

Vẽ luồng người dùng giúp tìm điểm chuyển tiếp:

~~~mermaid
flowchart TD
    A["Mở lịch"] --> B["Chọn chuỗi định kỳ"]
    B --> C["Chọn một occurrence"]
    C --> D["Chỉnh thời gian/phòng"]
    D --> E["Xác nhận thay đổi"]
    E --> F{"Kiểm tra xung đột"}
    F -->|"Hợp lệ"| G["Lưu thay đổi"]
    F -->|"Xung đột"| H["Hiển thị lỗi / phương án"]
    G --> I["Cập nhật lịch và event"]
    H --> C
~~~

Các nhánh lỗi, retry, hủy giữa chừng và chuyển trang có thể tạo test idea mới.

## 6. Dùng heuristic để tạo test idea

### 6.1. Heuristic là gợi ý tư duy, không phải expected

**Heuristic** là quy tắc kinh nghiệm giúp tester đặt câu hỏi hoặc tìm vùng dễ có lỗi. Heuristic không tự thay thế test basis và oracle. Một ý tưởng có thể đáng thử, nhưng expected vẫn cần căn cứ.

### 6.2. Heuristic theo dữ liệu

Hỏi:

- Giá trị nhỏ nhất/lớn nhất là gì?
- Null, rỗng, whitespace và ký tự Unicode được xử lý thế nào?
- Dữ liệu dài bất thường?
- Trùng ID hoặc external reference?
- Giá trị âm, zero hoặc sai kiểu?
- Thời gian qua nửa đêm, cuối tháng/năm hoặc timezone?
- Dữ liệu cũ trước migration?
- Chuỗi có nhiều occurrence hoặc quan hệ sâu?

Ví dụ: đặt định kỳ bắt đầu cuối tháng có thể bộc lộ cách xử lý ngày 29, 30, 31 ở các tháng tiếp theo.

### 6.3. Heuristic theo trạng thái

Hỏi:

- Hành động nào được phép ở mỗi trạng thái?
- Có thể gửi cùng hành động hai lần không?
- Trạng thái có thể bị quay ngược không?
- Điều gì xảy ra khi thao tác giữa chừng?
- Một state có thể được cập nhật từ nhiều nơi không?
- Có trạng thái nào không thể thoát ra?

Ví dụ: nhấn “Hủy chuỗi” hai lần hoặc hủy occurrence đã bị hủy.

### 6.4. Heuristic theo vai trò và quyền

Hỏi:

- Owner, Admin, Viewer và người ngoài tenant khác nhau thế nào?
- Người dùng mất quyền giữa phiên có thể tiếp tục thao tác không?
- UI ẩn nút nhưng API có bảo vệ không?
- Người dùng có thể đoán ID và truy cập booking khác không?
- Quyền thay đổi khi booking được chuyển owner không?

### 6.5. Heuristic theo thời gian và trình tự

Hỏi:

- Hai thao tác gần đồng thời?
- Retry sau timeout?
- Token hết hạn giữa luồng?
- Event đến sai thứ tự?
- Job chạy trước/sau khi trạng thái thay đổi?
- Clock client và server lệch?
- Thao tác xảy ra đúng tại boundary?

### 6.6. Heuristic theo tích hợp

Hỏi:

- Provider trả response chậm, lỗi hoặc sai schema?
- Message bị giao lặp?
- Webhook đến trước response?
- Provider nhận request nhưng response bị mất?
- Queue backlog hoặc worker restart?
- Mapping timezone, enum hoặc ID có chính xác?

### 6.7. Heuristic theo trải nghiệm người dùng

Hỏi:

- Người dùng hiểu trạng thái hiện tại không?
- Có thể nhấn hai lần vì phản hồi chậm?
- Thông báo lỗi có chỉ rõ cách khắc phục?
- Dữ liệu nhập có bị mất khi lỗi?
- Luồng bàn phím, screen reader hoặc viewport nhỏ có hoạt động?
- Nội dung có gây hiểu nhầm giữa “đã lưu” và “đang đồng bộ”?

### 6.8. Heuristic theo tài nguyên và môi trường

Hỏi:

- Mất mạng hoặc chuyển mạng?
- Tab bị đóng hoặc browser refresh?
- Session hết hạn?
- Storage/quota đầy?
- CPU/memory thấp?
- Browser/device khác?
- Locale, timezone và ngôn ngữ khác?

### 6.9. Bảng heuristic nhanh

| Góc nhìn | Câu hỏi khởi đầu | Ví dụ test idea |
| --- | --- | --- |
| Dữ liệu | Biên và dữ liệu bất thường? | Chuỗi bắt đầu ngày 31 |
| Trạng thái | Hành động lặp hoặc sai trạng thái? | Hủy occurrence đã hủy |
| Quyền | Vai trò khác nhau? | Viewer gọi API sửa chuỗi |
| Thời gian | Boundary, timeout, concurrency? | Hai người sửa cùng occurrence |
| Tích hợp | Provider/queue có lỗi? | Provider xử lý request nhưng response mất |
| UI/UX | Người dùng có hiểu và phục hồi được? | Refresh trong lúc lưu |
| Môi trường | Thiết bị/network/config khác? | Mất mạng khi xác nhận |
| Dữ liệu cũ | Migration/version có ảnh hưởng? | Mở chuỗi tạo trước bản nâng cấp |

## 7. Từ charter đến phiên khám phá có timebox

### 7.1. Timebox là gì?

**Timebox** là khoảng thời gian cố định dành cho một phiên, ví dụ 45 hoặc 60 phút. Timebox giúp giữ tập trung và giới hạn phạm vi. Khi hết thời gian, tester tổng kết, ghi phần chưa hoàn tất và đề xuất phiên tiếp theo.

Timebox không phải mục tiêu phải thao tác thật nhanh. Nó dành thời gian cho cả tìm hiểu, thiết kế, thực thi, ghi chép và debrief.

### 7.2. Phân bổ thời gian tham khảo

Với phiên 60 phút:

| Hoạt động | Thời lượng gợi ý |
| --- | ---: |
| Đọc charter, xác nhận môi trường/dữ liệu | 5 phút |
| Tìm hiểu luồng và đặt giả thuyết | 10 phút |
| Thiết kế/thực thi test idea | 30 phút |
| Điều tra finding và thu evidence | 10 phút |
| Debrief và ghi bước tiếp | 5 phút |

Tỷ lệ có thể thay đổi theo độ phức tạp. Nếu finding nghiêm trọng xuất hiện, cần ưu tiên ghi evidence và báo theo quy trình, không cố hoàn thành đủ số thao tác.

### 7.3. Session-based test management

Một cách tổ chức phổ biến là **session-based testing**:

- **Charter:** mục tiêu phiên.
- **Session:** khoảng thời gian thực hiện có timebox.
- **Session notes:** ghi hoạt động, test idea, kết quả và vấn đề.
- **Debrief:** tổng kết sau phiên.
- **Metrics:** thời gian khám phá, điều tra, ghi chép và các phát hiện.

Một session nên có ranh giới đủ rõ để người khác hiểu nó đã kiểm tra gì. Nếu charter thay đổi lớn, có thể ghi một charter mới hoặc đánh dấu phần mở rộng.

### 7.4. Không đánh giá phiên chỉ bằng số bug

Một phiên có thể tạo ra:

- Defect đã tái hiện.
- Rủi ro mới cần kiểm tra.
- Yêu cầu mơ hồ.
- Test case mới.
- Kết luận một giả thuyết không đúng.
- Vùng quan sát chưa đủ.
- Cải tiến về test data hoặc observability.

Số bug cao không tự chứng minh tester giỏi; số bug bằng zero cũng không chứng minh sản phẩm tốt. Hãy đánh giá chất lượng học được và độ bao phủ rủi ro.

## 8. Thực thi khám phá một cách có kỷ luật

### 8.1. Chu trình trong một thao tác

1. Nêu câu hỏi hoặc giả thuyết.
2. Chọn input và trạng thái ban đầu.
3. Thực hiện một hành động có mục đích.
4. Quan sát actual tại các điểm cần thiết.
5. So sánh với test basis hoặc invariant.
6. Ghi lại kết quả và bằng chứng.
7. Quyết định tiếp tục, đổi hướng hay dừng.

Ví dụ:

- Câu hỏi: sửa occurrence thứ ba có ảnh hưởng các occurrence còn lại không?
- Trạng thái: chuỗi sáu booking đã Confirmed.
- Thao tác: đổi phòng occurrence thứ ba.
- Quan sát: dữ liệu occurrence, series, calendar event và UI.
- Đánh giá: chỉ occurrence mục tiêu thay đổi theo yêu cầu.
- Tiếp theo: thử xung đột hoặc quyền Admin.

### 8.2. Thay đổi một biến khi cần tìm nguyên nhân

Khi điều tra một kết quả bất ngờ, giữ các điều kiện khác ổn định để hiểu tác động của biến đang thử. Ví dụ thay timezone nhưng giữ cùng thời điểm tuyệt đối, cùng tài khoản và cùng phòng.

Tuy nhiên, để khám phá tương tác, đôi khi cần kết hợp nhiều biến như role + trạng thái + timeout. Hãy ghi rõ tổ hợp và tránh suy luận nguyên nhân từ một lần thử nhiều biến không kiểm soát.

### 8.3. Quan sát nhiều lớp

Tùy claim, có thể cần quan sát:

- UI: thông báo, trạng thái và dữ liệu hiển thị.
- API: request/response, error code.
- Database: record và quan hệ.
- Queue: event, delivery count và lag.
- Worker: trace và side effect.
- External provider: trạng thái đồng bộ.
- Audit: ai thực hiện hành động và khi nào.

Không cần kiểm tra mọi lớp trong mọi thao tác. Chọn điểm quan sát theo mục tiêu và rủi ro.

### 8.4. Điều chỉnh khi có thông tin mới

Nếu phát hiện occurrence thứ ba bị cập nhật sai, các test idea tiếp theo có thể là:

- Chỉnh occurrence đầu hoặc cuối.
- Chỉnh một occurrence đã qua.
- Chỉnh occurrence có xung đột.
- Thử cùng thao tác bằng Viewer.
- Thử retry sau timeout.
- Kiểm tra event cũ có bị giữ lại.

Mỗi test idea mới nên liên hệ với finding hoặc rủi ro để phiên không trở thành chuỗi thao tác rời rạc.

## 9. Quản lý test data trong phiên khám phá

### 9.1. Dữ liệu phải phục vụ câu hỏi

Chuẩn bị dữ liệu theo charter:

- Chuỗi có số occurrence khác nhau.
- Booking đã Confirmed, Cancelled hoặc Expired.
- Phòng trống và phòng bị chiếm.
- Owner, Admin, Viewer.
- Tenant riêng.
- Ngày cuối tháng, timezone và khoảng thời gian biên.
- External reference hoặc event ID có thể đối chiếu.

### 9.2. Dùng dữ liệu có thể nhận diện và tái tạo

Mỗi dữ liệu quan trọng nên có:

- ID riêng.
- Nguồn tạo và thời điểm.
- Trạng thái ban đầu.
- Người sở hữu/tenant.
- Liên kết giữa series và occurrence.
- Cách reset hoặc cleanup.

Không dùng record chung mà người khác có thể sửa trong lúc khám phá.

### 9.3. Kiểm soát side effect

Đặc biệt với external system:

- Dùng tenant/sandbox test.
- Không gửi email hoặc notification thật ngoài phạm vi.
- Không tạo lịch trong calendar người dùng thật.
- Không xóa dữ liệu của người khác.
- Không chạy tải hoặc fault injection ngoài phê duyệt.
- Ghi lại dữ liệu cần dọn và người chịu trách nhiệm.

### 9.4. Seed và reset

Có thể dùng seed data hoặc script chuẩn bị môi trường nếu được dự án cho phép. Sau mỗi test, quyết định:

- Giữ dữ liệu để điều tra.
- Reset về trạng thái ban đầu.
- Tạo dữ liệu mới để tránh nhiễu.
- Đánh dấu record để cleanup sau phiên.

Không cleanup trước khi lưu evidence của defect.

## 10. Ghi chép và thu thập evidence

### 10.1. Session notes

Ghi lại tối thiểu:

- Charter ID và session ID.
- Build, environment, account/role.
- Thời gian bắt đầu/kết thúc.
- Test idea hoặc câu hỏi.
- Hành động và input.
- Actual và điểm quan sát.
- Evidence ID/đường dẫn.
- Finding, unknown và giả thuyết.
- Thay đổi hướng khám phá và lý do.

Ghi chép đủ để một tester khác hiểu điều đã xảy ra mà không cần đoán.

### 10.2. Tách observation khỏi interpretation

Ví dụ ghi chưa tốt:

> Hệ thống lỗi đồng bộ vì worker hỏng.

Cách ghi tốt hơn:

- **Observation:** Booking BK-201 có trạng thái Confirmed; queue có event EVT-81; sau 90 giây Calendar Provider chưa có externalReference BK-201.
- **Inference:** đồng bộ chưa hoàn tất tại thời điểm query.
- **Hypothesis:** worker có thể chưa xử lý event hoặc provider call thất bại.
- **Next check:** kiểm tra worker trace và retry history theo EVT-81.

Cách ghi này tránh biến giả thuyết thành nguyên nhân đã xác nhận.

### 10.3. Evidence cần có ngữ cảnh

Artifact nên gắn với:

- Timestamp/timezone.
- Build/commit.
- Environment/configuration.
- Test data ID.
- Request/correlation ID.
- Test step/charter.
- Cách thu thập và sanitization.

Không lưu token, password hoặc dữ liệu cá nhân nhạy cảm trong screenshot, log hay ticket.

### 10.4. Mẫu session note

~~~text
Session ID:
Charter ID:
Tester:
Build / environment:
Start / end:
Account / role / tenant:
Data / initial state:
Question or test idea:
Action / input:
Observation:
Expected / basis:
Evidence IDs:
Finding / unknown:
Hypothesis (unverified):
Next action:
~~~

## 11. Phân loại finding trong khi khám phá

### 11.1. Các loại finding

- **Defect candidate:** actual có vẻ lệch expected theo căn cứ hiện hành.
- **Confirmed defect:** đã có đủ căn cứ và evidence để mở defect theo quy trình.
- **Requirement question:** chưa có oracle rõ hoặc nguồn mâu thuẫn.
- **Risk observation:** phát hiện điểm yếu tiềm ẩn chưa tạo failure.
- **Usability issue:** người dùng có thể hiểu sai hoặc khó hoàn thành tác vụ.
- **Environment issue:** môi trường hoặc dữ liệu làm test không đáng tin.
- **Test idea:** câu hỏi mới cần phiên hoặc test riêng.
- **Positive observation:** hành vi quan trọng được xác nhận trong phạm vi thử.

### 11.2. Khi nào mở defect?

Trước khi mở defect, kiểm tra:

1. Có test basis hoặc oracle có thẩm quyền không?
2. Actual có thể tái hiện hoặc có evidence đủ rõ không?
3. Preconditions và build có được ghi không?
4. Kết quả có phải do dữ liệu/môi trường sai không?
5. Có defect trùng đã tồn tại không?
6. Impact và phạm vi ảnh hưởng là gì?

Nếu chưa đủ căn cứ, có thể ghi defect candidate hoặc clarification theo quy trình nhóm, không gán root cause tùy ý.

### 11.3. Ví dụ finding

**FIND-REC-03 — Hủy occurrence thứ ba làm thay đổi cả chuỗi**

- **Charter:** CH-RECURRENCE-EDIT-01.
- **Build:** RC-8, staging.
- **Precondition:** chuỗi S-100 có sáu occurrence Confirmed.
- **Action:** chọn occurrence O-103 và hủy.
- **Observation:** O-103 chuyển Cancelled; O-104 đến O-106 cũng chuyển Cancelled.
- **Expected basis:** quy tắc giả định cho phép hủy từng occurrence riêng lẻ.
- **Evidence:** screenshot, request ID, series/occurrence records, audit.
- **Impact:** người dùng có thể mất các cuộc họp khác trong chuỗi.
- **Status:** defect candidate, chờ xác minh nguồn và tái hiện.

### 11.4. Tái hiện trước khi chuyển giao

Để giúp developer điều tra:

- Tạo dữ liệu ban đầu có ID rõ.
- Ghi đúng role và thao tác.
- Giữ lại build và environment.
- Ghi actual theo thứ tự.
- Thu evidence trước cleanup.
- Xác định tần suất tái hiện.
- Không ghi nguyên nhân chưa xác minh như sự thật.

Sau khi defect được sửa, retest trường hợp tái hiện và bổ sung regression cho các hành vi lân cận.

## 12. Chuyển phát hiện thành test case có thể lặp lại

### 12.1. Từ khám phá tới scripted test

Khi một tình huống có giá trị lặp lại:

1. Xác định test basis và oracle.
2. Chọn precondition tối thiểu.
3. Ghi input và trạng thái ban đầu.
4. Viết các bước cần thiết, tránh bước thừa.
5. Xác định expected cho response và side effect.
6. Lưu evidence và cleanup.
7. Liên kết với requirement/risk/defect.
8. Chọn chạy manual hay automation.

Ví dụ finding hủy nhầm cả chuỗi có thể chuyển thành:

**TC-RECURRENCE-CANCEL-ONE-01 — Hủy một occurrence không hủy phần còn lại**

- **Precondition:** series S-200 có sáu occurrence Confirmed.
- **Action:** hủy occurrence thứ ba bằng owner.
- **Expected:** occurrence thứ ba Cancelled; các occurrence còn lại giữ trạng thái theo yêu cầu.
- **Oracle:** query trạng thái từng occurrence và kiểm tra event tương ứng.
- **Evidence:** series ID, occurrence IDs, request, audit và calendar state.

### 12.2. Không tự động hóa mọi thao tác khám phá

Nên tự động hóa khi:

- Oracle rõ.
- Test có tính lặp lại và giá trị regression.
- Dữ liệu/environment có thể quản lý.
- Kết quả quan sát ổn định.
- Chi phí bảo trì phù hợp.

Giữ exploratory/manual khi cần quan sát trải nghiệm, khám phá hành vi mới, đánh giá nội dung hoặc tạo câu hỏi tiếp theo. Automation có thể hỗ trợ thu thập evidence nhưng không thay thế tư duy khám phá.

### 12.3. Từ test idea thành backlog

Những câu hỏi chưa giải quyết có thể được đưa vào:

- Test case backlog.
- Risk register.
- Requirement clarification.
- Defect backlog.
- Automation candidate list.
- Environment/data improvement.
- Exploratory charter tiếp theo.

Ghi owner và mức ưu tiên để insight không mất sau phiên.

## 13. Đánh giá coverage của phiên khám phá

### 13.1. Coverage theo charter

Hãy xem:

- Các câu hỏi trong charter đã được điều tra chưa?
- Các luồng và trạng thái quan trọng nào đã đi qua?
- Test idea nào đã chạy, bị bỏ qua hoặc bị Blocked?
- Những rủi ro nào đã có evidence?
- Những unknown nào vẫn còn?

Không đo coverage bằng số click hoặc số phút thao tác.

### 13.2. Coverage theo mô hình sản phẩm

Có thể lập ma trận:

| Góc nhìn | Vùng đã khám phá | Khoảng trống |
| --- | --- | --- |
| Function | Tạo và sửa occurrence | Hủy cả chuỗi |
| State | Confirmed, PartiallyCancelled | Expired, Completed |
| Role | Employee owner | Admin, Viewer |
| Data | Sáu occurrence, ngày thường | Cuối tháng, timezone khác |
| Integration | API và database | Calendar callback, notification retry |
| Time | Thao tác tuần tự | Concurrent update |
| Environment | Chrome desktop staging | Mobile và browser khác |

Ma trận này không tự chứng minh chất lượng, nhưng giúp nhóm nhìn rõ phạm vi đã quan sát.

### 13.3. Risk coverage

Một rủi ro có thể được xem xét theo:

- Đã có test idea hoặc test case nào?
- Đã thực thi trên build mục tiêu chưa?
- Evidence có trực tiếp hỗ trợ claim không?
- Điều kiện đại diện đến đâu?
- Có defect hoặc unknown chưa giải quyết?
- Rủi ro còn lại có owner không?

Rủi ro cao chưa được kiểm tra cần được nêu rõ ngay cả khi phiên đã phát hiện nhiều vấn đề nhỏ.

### 13.4. Coverage không đồng nghĩa với đảm bảo tuyệt đối

Một phiên khám phá không thể kiểm tra mọi tổ hợp. Hãy báo cáo phạm vi thực tế, không nói “đã kiểm tra toàn bộ chức năng” nếu mới đi qua một luồng và vài dữ liệu.

## 14. Debrief và kết thúc phiên

### 14.1. Debrief là gì?

**Debrief** là phần tổng kết sau phiên giữa tester và người liên quan. Mục tiêu là truyền đạt:

- Đã khám phá gì?
- Học được điều gì?
- Phát hiện nào đáng chú ý?
- Rủi ro nào tăng hoặc giảm?
- Test idea nào chưa chạy?
- Evidence nào đã lưu?
- Cần hành động gì tiếp theo?

### 14.2. Câu hỏi debrief

- Charter ban đầu có được đáp ứng không?
- Có thay đổi hướng khám phá không? Vì sao?
- Defect/finding nào cần triage ngay?
- Có giả định nào bị bác bỏ?
- Test basis có điểm mơ hồ nào?
- Vùng nào chưa được quan sát?
- Có test case nào nên đưa vào regression?
- Cần môi trường hoặc dữ liệu nào cho phiên sau?
- Có rủi ro nào cần owner chấp nhận hoặc xử lý?

### 14.3. Ví dụ debrief ngắn

> Phiên CH-RECURRENCE-EDIT-01 kéo dài 60 phút trên RC-8/staging. Đã khám phá sửa một occurrence, kiểm tra role Employee và đối chiếu series/occurrence trong database. Phát hiện candidate: hủy occurrence thứ ba làm hủy các occurrence còn lại. Đã lưu request ID, record và screenshot; chưa xác minh Calendar Provider callback. Chưa thử Admin, timezone khác hoặc cập nhật đồng thời. Đề xuất tái hiện finding, xác nhận rule hủy riêng lẻ và tạo regression cho trạng thái các occurrence còn lại.

### 14.4. Exit criteria

Có thể kết thúc phiên khi:

- Timebox hết hoặc mục tiêu đã đạt đủ cho phiên.
- Evidence quan trọng đã được lưu.
- Finding có thông tin tối thiểu để triage.
- Unknown và test idea còn lại được ghi.
- Dữ liệu/môi trường được để ở trạng thái an toàn.
- Next action và owner được xác định.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Khám phá không có charter | Dễ lan man, khó đánh giá coverage | Xác định mục tiêu, rủi ro và timebox |
| Chỉ thao tác theo cảm giác | Khó biết vì sao chọn test và khó tái hiện | Ghi câu hỏi, giả thuyết và test idea |
| Chỉ tìm bug | Bỏ qua hiểu biết, unknown và test basis thiếu | Ghi cả insight, risk và clarification |
| Không ghi dữ liệu/trạng thái ban đầu | Người khác không tái hiện được | Ghi ID, role, state, build và environment |
| Gọi mọi hành vi lạ là defect | Tạo issue không có oracle | Kiểm tra test basis và phân loại finding |
| Không quan sát side effect | Bỏ sót dữ liệu/event sai | Chọn điểm quan sát theo claim |
| Timebox chỉ dành cho thao tác | Thiếu thời gian lưu evidence và debrief | Dành thời gian cho cả ghi chép và tổng kết |
| Chạy quá nhiều biến cùng lúc | Khó hiểu nguyên nhân | Cô lập biến khi điều tra; ghi tổ hợp khi khám phá tương tác |
| Cleanup trước khi lưu bằng chứng | Mất khả năng điều tra | Thu evidence trước cleanup |
| Chỉ đo số bug | Đánh giá sai chất lượng phiên | Xem risk coverage, insight và follow-up |
| Không chuyển finding thành regression | Lỗi cũ có thể tái xuất hiện | Tạo test case lặp lại cho hành vi quan trọng |
| Tuyên bố coverage tuyệt đối | Kết luận vượt phạm vi | Báo vùng đã và chưa quan sát |

## 16. Bài thực hành: khám phá chức năng chỉnh sửa recurrence

### 16.1. Bối cảnh

Một build mới cho phép người dùng chỉnh sửa một occurrence trong chuỗi đặt phòng định kỳ. Yêu cầu giả định:

- Owner có thể chỉnh sửa một occurrence chưa bắt đầu.
- Các occurrence khác giữ nguyên nếu người dùng chọn chỉ sửa một lần.
- Phòng mới phải còn trống.
- Sau khi lưu, booking nội bộ và Calendar Provider cần được đồng bộ theo contract.
- Nếu đồng bộ ngoài chưa hoàn tất, UI phải thể hiện trạng thái phù hợp.
- Admin có quyền chỉnh sửa trong phạm vi tenant được ủy quyền.

**Nhiệm vụ:**

1. Viết một charter dài 45–60 phút.
2. Liệt kê ít nhất tám câu hỏi khám phá theo data, state, role, time, integration và UX.
3. Chuẩn bị test data cho chuỗi sáu occurrence, một occurrence đã qua và một phòng bị chiếm.
4. Thực thi hoặc mô tả một chuỗi test idea thích nghi: sửa hợp lệ → xung đột → retry → kiểm tra side effect.
5. Ghi một observation và một hypothesis riêng biệt.
6. Tạo một finding có evidence và impact.
7. Lập bảng vùng đã khám phá và unknown.
8. Chọn một phát hiện có thể chuyển thành regression test.
9. Viết debrief ngắn và next action.

### 16.2. Gợi ý charter

~~~text
Charter ID: CH-RECURRENCE-EDIT-02
Explore: Sửa một occurrence trong chuỗi
With: Employee owner, Admin, 6 occurrence, phòng trống và phòng bị chiếm
To discover: State consistency, authorization, conflict handling, calendar sync
Constraints: Staging/tenant test; không gửi thông báo thật
Timebox: 50 phút
Evidence: Request/response, series/occurrence records, audit, provider state
~~~

### 16.3. Gợi ý test idea

| Test idea | Câu hỏi | Điểm quan sát |
| --- | --- | --- |
| Sửa occurrence giữa chuỗi | Các occurrence khác có giữ nguyên? | Series và occurrence records |
| Chọn phòng bị chiếm | Có từ chối đúng và giữ dữ liệu cũ? | API, DB, UI |
| Refresh khi đang lưu | Có tạo request lặp hoặc trạng thái sai? | Request ID, idempotency, record |
| Owner sửa occurrence đã qua | Có bị chặn theo rule? | Response và state |
| Admin tenant khác sửa | Có bị từ chối? | Authorization và audit |
| Provider timeout | UI có hiển thị Pending/Failed? | Queue, worker trace, provider |
| Gửi lại request | Có duplicate side effect? | Booking/event IDs |
| Timezone khác | Thời điểm có giữ đúng instant? | Stored timestamp và UI |

### 16.4. Tiêu chí tự đánh giá

Bài làm tốt khi:

- Charter có mục tiêu và giới hạn rõ.
- Test idea gắn với rủi ro và mô hình sản phẩm.
- Thao tác thích nghi dựa trên observation.
- Expected có căn cứ, không suy đoán.
- Evidence có thể truy vết và tái hiện.
- Finding phân biệt observation với hypothesis.
- Debrief nêu cả điều đã học và điều chưa quan sát.

## 17. Mẫu hồ sơ dùng trong dự án

### 17.1. Exploratory charter

~~~text
Charter ID:
Explore:
With (role / data / environment / tools):
To discover (risk / question / behavior):
Test basis / oracle:
Constraints / safety:
Timebox:
Evidence required:
Owner / participants:
~~~

### 17.2. Session notes

~~~text
Session ID / Charter ID:
Tester:
Build / environment:
Start / end:
Initial state / test data:
Question / test idea:
Action:
Observation:
Expected / basis:
Evidence ID:
Inference / hypothesis:
Finding / unknown:
Next idea:
~~~

### 17.3. Finding record

~~~text
Finding ID:
Title:
Charter / Session:
Build / environment:
Preconditions:
Steps / action:
Expected / test basis:
Actual / observation:
Evidence:
Frequency / reproducibility:
Impact / risk:
Classification:
Open question / hypothesis:
Follow-up owner:
~~~

### 17.4. Debrief record

~~~text
Session / Charter ID:
Objective:
Areas explored:
Areas not explored:
Time spent (learning / design / execution / investigation / notes):
Findings:
Evidence saved:
Risks changed:
Assumptions confirmed / rejected:
Test cases to create:
Unknowns / clarification:
Next action / owner:
~~~

## 18. Tổng kết: khám phá có định hướng tạo ra hiểu biết và bằng chứng

Kiểm thử khám phá kết hợp học, thiết kế và thực thi trong một chu trình liên tục. Người kiểm thử dùng hiểu biết hiện tại để đặt câu hỏi, thực hiện phép kiểm tra, quan sát kết quả và điều chỉnh hướng đi. Cách tiếp cận này đặc biệt hữu ích khi tính năng mới, yêu cầu chưa đầy đủ hoặc tương tác phức tạp khiến nhóm chưa thể dự đoán mọi test case từ đầu.

Hãy giữ sáu nguyên tắc:

1. **Bắt đầu bằng charter:** biết vùng cần khám phá và rủi ro cần tìm hiểu.
2. **Dùng heuristic để đặt câu hỏi:** dữ liệu, trạng thái, quyền, thời gian, tích hợp và trải nghiệm.
3. **Thực thi có mục đích:** mỗi thao tác trả lời một câu hỏi hoặc kiểm tra một giả thuyết.
4. **Ghi evidence và phân biệt suy luận:** để người khác hiểu, xác minh và tái hiện.
5. **Debrief và đánh giá coverage:** nêu điều đã biết, điều chưa quan sát và rủi ro còn lại.
6. **Chuyển insight thành hành động:** defect, clarification, test case, automation candidate hoặc charter tiếp theo.

Một phiên khám phá tốt không phải là thao tác càng nhiều càng tốt. Nó tạo ra **hiểu biết có thể sử dụng, phát hiện có thể điều tra và bằng chứng có thể giải thích**, trong phạm vi và thời gian đã xác định.
