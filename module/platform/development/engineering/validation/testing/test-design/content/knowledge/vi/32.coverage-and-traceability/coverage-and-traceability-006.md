# Ghi lý do loại trừ trường hợp không khả thi

Trong quá trình thiết kế test, có những trường hợp kiểm thử không thể thực hiện trong điều kiện hiện tại hoặc không thể thực hiện một cách an toàn, hợp pháp và có giá trị. Ví dụ, không thể tạo một lỗi phần cứng hiếm trên môi trường dùng chung; không được gửi giao dịch phá hủy tới hệ thống production; nhà cung cấp bên ngoài không cung cấp sandbox cho một trạng thái cụ thể; hoặc điều kiện tiền đề của một nhánh nghiệp vụ không thể được tạo trong môi trường kiểm thử.

Loại trừ một test case có thể là quyết định hợp lý, nhưng nếu chỉ ghi “không test được” hoặc xóa trường hợp khỏi danh sách, nhóm dự án sẽ mất khả năng biết phần nào chưa được xác minh và rủi ro nào còn tồn tại. Một trường hợp bị loại trừ không tự động có nghĩa là yêu cầu không áp dụng, đã được kiểm thử bằng cách khác hoặc không còn rủi ro.

Vì vậy, mỗi quyết định loại trừ cần có lý do cụ thể, bằng chứng, phạm vi ảnh hưởng, phương án thay thế đã cân nhắc, rủi ro còn lại, người chịu trách nhiệm và điều kiện xem xét lại. Bài học này hướng dẫn ghi nhận và truy vết các trường hợp không khả thi để báo cáo độ bao phủ trung thực và giúp người có thẩm quyền đưa ra quyết định chấp nhận rủi ro có hiểu biết.

Sau bài học, người học có thể:

- Phân biệt trường hợp không khả thi với không áp dụng, bị chặn, hoãn và chưa kiểm thử.
- Đánh giá tính khả thi dựa trên môi trường, dữ liệu, quyền, thiết bị, chi phí, an toàn và giới hạn kỹ thuật.
- Ghi lý do loại trừ cụ thể, có bằng chứng và giới hạn phạm vi.
- Đánh giá ảnh hưởng của việc loại trừ tới requirement, coverage và rủi ro sản phẩm.
- Xem xét phương án thay thế như mô phỏng, test double, contract test hoặc kiểm thử ở môi trường khác.
- Phân biệt coverage được xác minh trực tiếp với coverage được hỗ trợ bằng bằng chứng thay thế.
- Ghi nhận phê duyệt, chấp nhận rủi ro và trách nhiệm theo dõi.
- Xác định điều kiện và thời điểm đưa trường hợp trở lại kế hoạch kiểm thử.
- Duy trì truy vết từ yêu cầu tới test, quyết định loại trừ và bằng chứng.

## 1. Vì sao cần ghi lý do loại trừ?

Danh sách test thường bắt đầu từ requirement, quy tắc nghiệp vụ, rủi ro và kỹ thuật thiết kế test. Trong thực tế, không phải trường hợp nào cũng có thể chạy trực tiếp. Nếu loại bỏ một trường hợp mà không lưu dấu vết, người đọc báo cáo có thể hiểu nhầm rằng:

- Trường hợp đó không nằm trong phạm vi yêu cầu.
- Trường hợp đó đã được kiểm tra và pass.
- Một test khác đã bao phủ đầy đủ hành vi tương đương.
- Rủi ro đã được xử lý hoặc không đáng kể.

Những kết luận này có thể sai. Ghi nhận loại trừ giúp trả lời bốn câu hỏi:

1. **Điều gì không được kiểm thử?** Xác định chính xác test condition, input, trạng thái hoặc môi trường bị loại trừ.
2. **Vì sao không thể hoặc không nên kiểm thử?** Nêu nguyên nhân và bằng chứng.
3. **Rủi ro nào còn lại?** Mô tả hậu quả nếu hành vi chưa được xác minh có lỗi.
4. **Ai quyết định và khi nào xem xét lại?** Ghi người phê duyệt, owner và trigger tái đánh giá.

### 1.1. Loại trừ là một quyết định có ảnh hưởng tới coverage

Khi bỏ một trường hợp, phần coverage liên quan có thể giảm hoặc vẫn còn một phần nhờ phương pháp thay thế. Không được tự động giữ nguyên trạng thái “đã bao phủ” chỉ vì test case đã bị loại khỏi execution plan.

Ví dụ, một test cần xác minh thiết bị ngoại vi bị ngắt kết nối đột ngột. Nếu không có thiết bị thật, nhóm có thể dùng simulator để kiểm tra phản ứng của ứng dụng. Simulator có thể bao phủ logic xử lý lỗi, nhưng không chứng minh được hành vi điện, firmware hoặc timing của thiết bị thật. Báo cáo cần nêu rõ phần nào được kiểm tra và phần nào còn bỏ ngỏ.

### 1.2. Loại trừ không phải cách làm đẹp báo cáo

Không loại bỏ test chỉ vì test khó, tốn thời gian, thường fail hoặc có khả năng phát hiện defect. Những lý do như “không tiện”, “không kịp” hoặc “test hay đỏ” cần được điều tra và xử lý bằng kế hoạch phù hợp. Nếu không thể chạy trong release hiện tại, hãy ghi trạng thái hoãn hoặc chưa kiểm thử và thể hiện rủi ro còn lại.

## 2. Phân biệt các trạng thái thường bị nhầm lẫn

Trước khi ghi lý do, cần chọn đúng trạng thái. Các trạng thái dưới đây có ý nghĩa khác nhau và có thể được ánh xạ sang workflow của tổ chức.

| Trạng thái | Ý nghĩa | Có được tính là đã kiểm thử không? | Ví dụ |
|---|---|---|---|
| Excluded – loại trừ | Có quyết định rõ ràng không thực hiện test condition này trong phạm vi xác định | Không | Không thể tạo lỗi mất điện vật lý trong môi trường an toàn hiện có |
| Not applicable – không áp dụng | Điều kiện không thuộc sản phẩm, cấu hình hoặc phạm vi yêu cầu | Không cần chạy nếu có căn cứ xác nhận | Thiết bị không có pin nên test cảnh báo pin yếu không áp dụng |
| Blocked – bị chặn | Test dự kiến thực hiện nhưng đang thiếu điều kiện hoặc dependency tạm thời | Không | Sandbox nhà cung cấp đang bảo trì |
| Deferred – hoãn | Test vẫn cần thiết nhưng được chuyển sang thời điểm hoặc release khác | Chưa | Kiểm thử tải lớn được lên lịch sau khi cấp môi trường |
| Not run – chưa chạy | Chưa có kết quả thực thi; lý do có thể chưa được phân loại | Không | Test chưa được đưa vào execution run |
| Failed – thất bại | Test đã chạy và kết quả thực tế không đáp ứng expected result | Đã chạy, kết quả không đạt | API trả trạng thái sai |
| Passed – đạt | Test đã chạy và bằng chứng đáp ứng expected result | Có | Giá trị biên được chấp nhận đúng |
| Partially covered – bao phủ một phần | Có phương pháp khác kiểm tra một phần hành vi, nhưng chưa thay thế đầy đủ test gốc | Chỉ phần được xác minh mới được ghi nhận | Simulator kiểm tra logic ứng dụng nhưng không kiểm tra phần cứng |

Không dùng `Not applicable` để che một test bị chặn. Không dùng `Excluded` thay cho `Deferred` nếu nhóm vẫn dự định chạy test trong release sau. Không dùng `Passed` cho một test chưa chạy chỉ vì có tài liệu hoặc review hỗ trợ một phần.

### 2.1. Cây quyết định chọn trạng thái

```mermaid
flowchart TD
    A[Đánh giá test condition] --> B{Yêu cầu có áp dụng?}
    B -->|Không| C[Not applicable + căn cứ]
    B -->|Có| D{Đã thực thi?}
    D -->|Có| E{Expected result đạt?}
    E -->|Có| F[Passed]
    E -->|Không| G[Failed]
    D -->|Không| H{Có thể chạy sau khi gỡ blocker?}
    H -->|Có, sẽ chạy sau| I[Blocked hoặc Deferred]
    H -->|Không trong phạm vi xác định| J[Đánh giá Excluded]
    H -->|Chưa rõ| K[Not run + làm rõ lý do]
```

Sơ đồ là hướng dẫn phân loại. Tổ chức có thể dùng tên trạng thái khác, nhưng cần giữ ý nghĩa và không làm sai báo cáo coverage.

## 3. Khi nào một test case thực sự không khả thi?

Không khả thi (infeasible) nghĩa là không thể thực hiện test condition theo cách trực tiếp trong phạm vi, môi trường và ràng buộc đã xác định, hoặc việc thực hiện tạo rủi ro không chấp nhận được. Kết luận này cần có bằng chứng, không chỉ dựa vào cảm giác.

### 3.1. Thiếu thiết bị hoặc môi trường cần thiết

Ví dụ:

- Không có thiết bị phần cứng hoặc phiên bản firmware mục tiêu.
- Không có môi trường mô phỏng chính xác cho một lỗi vật lý.
- Không thể tạo tải hoặc quy mô dữ liệu cần thiết trong môi trường hiện tại.
- Hệ thống phụ thuộc một vùng địa lý hoặc nhà mạng không có sẵn trong lab.

Ghi rõ thiết bị/phiên bản/môi trường nào thiếu, vì sao không thể mượn hoặc mô phỏng và phạm vi test bị ảnh hưởng.

### 3.2. Ràng buộc an toàn hoặc bảo vệ dữ liệu

Ví dụ:

- Không được cố ý làm hỏng dữ liệu khách hàng thật.
- Không được cắt nguồn điện hoặc mạng của hệ thống production đang phục vụ người dùng.
- Không được tạo giao dịch tài chính thật để kiểm tra nhánh lỗi.
- Không được gửi dữ liệu cá nhân thật tới môi trường không được phép.

Đây có thể là lý do hợp lệ để loại trừ cách thực hiện trực tiếp. Tuy nhiên, cần tìm môi trường an toàn, dữ liệu giả, simulator hoặc cách kiểm thử thay thế trước khi kết luận không thể xác minh yêu cầu.

### 3.3. Giới hạn pháp lý, hợp đồng hoặc quyền truy cập

Ví dụ:

- Không có quyền thực hiện thao tác trên hệ thống do bên thứ ba quản lý.
- Hợp đồng với nhà cung cấp không cho phép tạo một loại giao dịch thử.
- Dữ liệu hoặc thao tác bị hạn chế theo chính sách bảo mật.

Ghi căn cứ ở mức có thể chia sẻ, người sở hữu quyết định và giới hạn phạm vi. Không đưa bí mật hợp đồng hoặc dữ liệu nhạy cảm vào test record nếu không cần thiết.

### 3.4. Không thể tạo precondition trong môi trường hiện có

Một nhánh nghiệp vụ có thể yêu cầu trạng thái rất hiếm hoặc dữ liệu lịch sử không thể tái tạo. Ví dụ, một tài khoản phải có chuỗi giao dịch đã tồn tại từ nhiều năm trước hoặc một lỗi chỉ xuất hiện sau một trạng thái migration cụ thể.

Trước khi loại trừ, cần xem xét:

- Tạo fixture trực tiếp có hợp lệ không?
- Có thể dùng snapshot hoặc dữ liệu đã ẩn danh không?
- Có thể mô phỏng sự kiện tạo trạng thái không?
- Có thể kiểm tra invariant ở tầng thấp hơn không?
- Có thể tạo môi trường riêng từ dữ liệu tổng hợp không?

Nếu không có cách nào tạo precondition đáng tin cậy, ghi rõ bước nào không thể tái tạo và bằng chứng đã thử.

### 3.5. Chi phí hoặc thời gian vượt phạm vi đã thống nhất

Một test có thể cần nhiều tuần chạy ổn định, chi phí thiết bị lớn hoặc tài nguyên chuyên dụng. Đây thường là quyết định ưu tiên/phạm vi hơn là bất khả thi tuyệt đối.

Ghi rõ:

- Ước lượng thời gian và chi phí.
- Tại sao test không thể thực hiện trong cửa sổ hiện tại.
- Mức rủi ro của hành vi chưa xác minh.
- Phương án giảm rủi ro tạm thời.
- Thời điểm hoặc điều kiện xem xét lại.

Không đổi một test “chưa đủ thời gian” thành `Not applicable` hoặc tuyên bố yêu cầu đã được bao phủ.

### 3.6. Không có điểm quan sát để xác minh kết quả

Một thao tác có thể xảy ra trong hệ thống ngoài nhưng không có API, log, metric hoặc bằng chứng độc lập để biết kết quả. Khi đó, test không thể xác nhận expected result đáng tin cậy.

Trước khi loại trừ, đánh giá khả năng bổ sung:

- Correlation ID hoặc audit event.
- Read-only status endpoint.
- Test hook hoặc diagnostic signal ở môi trường kiểm thử.
- Bằng chứng từ nhà cung cấp.
- Kiểm tra gián tiếp qua kết quả nghiệp vụ cuối.

Nếu vẫn không thể quan sát, ghi rõ điều gì không thể xác minh; đừng kết luận hành vi đúng chỉ vì không thấy lỗi.

## 4. Loại trừ test, không loại trừ requirement

Một requirement có thể được kiểm tra bằng nhiều test condition. Không thể chạy một trường hợp cụ thể không có nghĩa là requirement đó tự động bị loại khỏi phạm vi.

Ví dụ requirement:

> Hệ thống phải không mất dữ liệu đã commit khi tiến trình bị dừng đột ngột.

Các trường hợp kiểm thử có thể gồm:

- Dừng tiến trình ngay sau commit.
- Dừng tiến trình trước commit.
- Mất kết nối database trong lúc commit.
- Khởi động lại sau khi outbox đã được ghi.
- Đọc lại dữ liệu sau recovery.

Nếu không thể dừng tiến trình production hoặc thiết bị vật lý, có thể vẫn kiểm tra các trường hợp tương đương trong môi trường cô lập. Chỉ loại trừ một condition cụ thể khi có lý do; vẫn duy trì truy vết requirement và các test thay thế.

### 4.1. Ghi phạm vi loại trừ chính xác

Không ghi chung:

> Không kiểm thử recovery.

Nên ghi:

> Loại trừ test cắt nguồn vật lý của node đang chạy production trong release này. Các trường hợp process crash trong môi trường cô lập và recovery từ database commit đã được kiểm thử riêng. Hành vi mất nguồn ở cấp phần cứng vẫn chưa được xác minh.

Phạm vi cụ thể giúp tránh suy rộng kết quả của một test thay thế.

### 4.2. Không loại trừ toàn bộ nhóm test khi chỉ một biến thể không khả thi

Nếu không thể test một trình duyệt cũ đã hết hỗ trợ, vẫn có thể test các trình duyệt còn nằm trong ma trận hỗ trợ. Nếu không thể kiểm tra một kích thước tải cực lớn, vẫn có thể kiểm tra các mức tải thấp hơn và ghi rõ khoảng chưa được xác minh.

## 5. Các câu hỏi trước khi quyết định loại trừ

Trước khi phê duyệt, hãy xem xét theo thứ tự:

1. Test condition có thực sự thuộc phạm vi sản phẩm và requirement không?
2. Expected result có đủ rõ để đánh giá không?
3. Có thể tạo precondition bằng fixture, dữ liệu tổng hợp hoặc snapshot không?
4. Có môi trường, simulator hoặc test double phù hợp không?
5. Có thể kiểm tra cùng invariant ở tầng khác không?
6. Có thể chia test thành các phần nhỏ hơn để xác minh phần khả thi không?
7. Có thể thực hiện thủ công hoặc trong một cửa sổ kiểm thử chuyên biệt không?
8. Việc thực hiện trực tiếp có rủi ro an toàn, pháp lý hoặc vận hành không?
9. Nếu bỏ test, rủi ro còn lại có chấp nhận được không và ai có thẩm quyền chấp nhận?
10. Điều kiện nào sẽ làm test trở nên khả thi trong tương lai?

Chỉ sau khi đánh giá các lựa chọn hợp lý mới kết luận loại trừ. Việc không có môi trường hiện tại không chứng minh rằng test không thể thực hiện ở bất kỳ môi trường nào.

## 6. Bằng chứng cần có cho lý do loại trừ

Một lý do đáng tin cậy cần dựa trên bằng chứng có thể xem xét lại.

### 6.1. Các loại bằng chứng

- Ma trận môi trường/thiết bị cho thấy cấu hình cần thiết không có.
- Tài liệu nhà cung cấp xác nhận không có sandbox hoặc không hỗ trợ trạng thái đó.
- Quy định an toàn, quyền truy cập hoặc hợp đồng liên quan.
- Log thử nghiệm cho thấy precondition không thể tạo bằng các cách đã thử.
- Kết quả đánh giá kỹ thuật về giới hạn mô phỏng hoặc observability.
- Ước lượng tài nguyên, thời gian và cửa sổ triển khai.
- Phân tích rủi ro và tác động nếu không kiểm thử.

### 6.2. Bằng chứng phải gắn với phạm vi

Một ảnh chụp môi trường thiếu thiết bị có thể chứng minh thiết bị không có ở lab đó, nhưng không chứng minh toàn tổ chức không có thiết bị. Hãy ghi môi trường, ngày đánh giá, người kiểm tra và giới hạn của bằng chứng.

### 6.3. Bằng chứng không đủ

Các ghi chú sau không đủ để phê duyệt loại trừ:

- “Không có thời gian.”
- “Khó test.”
- “Chưa từng xảy ra.”
- “Không quan trọng.”
- “QA không làm được.”
- “Test hay fail.”

Chúng có thể là tín hiệu để điều tra thêm, nhưng chưa mô tả điều kiện không khả thi, phạm vi hoặc rủi ro.

## 7. Đánh giá phương án thay thế

Khi không thể chạy test trực tiếp, hãy xem liệu có phương pháp khác xác minh được cùng một phần yêu cầu hay không.

| Phương án | Có thể hữu ích khi | Giới hạn cần ghi |
|---|---|---|
| Simulator/emulator | Thiết bị hoặc môi trường vật lý không sẵn có | Không chứng minh đầy đủ timing, firmware hoặc đặc tính vật lý |
| Stub/mock/fake | Cần kiểm tra phản ứng của ứng dụng khi dependency trả lỗi hoặc dữ liệu cụ thể | Không chứng minh dependency thật hoạt động đúng |
| Contract test | Cần xác minh giao tiếp giữa provider và consumer | Không thay thế toàn bộ integration/end-to-end behavior |
| Integration test ở môi trường khác | Lab hiện tại thiếu cấu hình nhưng có môi trường chuyên dụng | Cần ghi khác biệt cấu hình và tính đại diện |
| Static analysis/code review | Hành vi khó kích hoạt nhưng có thể kiểm tra một số thuộc tính cấu trúc | Không chứng minh runtime behavior trong mọi tình huống |
| Fault injection | Cần tạo lỗi mạng, process hoặc dependency có kiểm soát | Phạm vi injection có thể không tương đương lỗi vật lý thật |
| Manual test có kiểm soát | Cần thao tác chuyên dụng hoặc đánh giá quan sát | Khả năng lặp lại và quy mô có giới hạn |
| Production monitoring/canary | Không thể tái tạo đầy đủ tải hoặc dữ liệu thật trong lab | Không thay thế pre-release test; cần guardrail và kế hoạch rollback |
| Formal/model-based analysis | Cần chứng minh một số invariant hoặc trạng thái phức tạp | Phụ thuộc tính đúng của mô hình và phạm vi được mô hình hóa |

### 7.1. Phương án thay thế phải kiểm tra đúng thuộc tính

Ví dụ, mock payment provider có thể kiểm tra ứng dụng xử lý `PaymentTimeout` và không xác nhận đơn sai. Nó không chứng minh nhà cung cấp thật không thu tiền hai lần khi mất response. Hai thuộc tính khác nhau và cần bằng chứng khác nhau.

### 7.2. Ghi rõ mức bao phủ của phương án thay thế

Có thể phân loại:

- **Equivalent for stated condition:** phương án thay thế được đánh giá là đủ tương đương cho đúng thuộc tính và phạm vi đã nêu.
- **Partial coverage:** xác minh được một phần hành vi.
- **Supporting evidence only:** hỗ trợ đánh giá nhưng không thay thế test thực thi.
- **No substitute:** chưa có phương án thay thế phù hợp.

Không ghi “đã bao phủ” chung chung nếu phương pháp thay thế chỉ kiểm tra một tầng hoặc một phần hành vi.

## 8. Đánh giá rủi ro còn lại

Khi một test bị loại trừ, rủi ro của hành vi chưa được xác minh vẫn tồn tại. Cần mô tả rủi ro theo tác động và khả năng xảy ra trong bối cảnh sản phẩm.

### 8.1. Các yếu tố đánh giá

- **Impact:** hậu quả nếu hành vi có defect.
- **Likelihood/exposure:** khả năng hoặc tần suất tình huống xảy ra.
- **Detectability:** khả năng phát hiện vấn đề bằng monitoring hoặc kiểm tra khác.
- **Scope:** số người dùng, dữ liệu, hệ thống hoặc khu vực bị ảnh hưởng.
- **Reversibility:** có thể khôi phục sau lỗi hay không.
- **Compensating controls:** biện pháp khác đang giảm rủi ro.

Có thể dùng ma trận rủi ro của tổ chức. Không tự tạo điểm số chính thức nếu chưa có quy ước chung; nếu dùng thang định tính, ghi rõ ý nghĩa từng mức.

### 8.2. Ví dụ đánh giá rủi ro

| Trường hợp bị loại trừ | Tác động tiềm ẩn | Biện pháp giảm thiểu | Rủi ro còn lại |
|---|---|---|---|
| Không test mất điện vật lý của thiết bị | Dữ liệu có thể mất khi power loss | Test process crash, kiểm tra durability và recovery ở lab | Chưa xác minh phần cứng và timing mất nguồn |
| Không test provider thật khi timeout | Có thể tạo giao dịch trùng hoặc trạng thái thanh toán mơ hồ | Mock timeout, contract test và idempotency test | Hành vi thực tế của provider chưa được chứng minh |
| Không test tải cực đại trong release | Có thể quá tải khi traffic đột biến | Test tải ở mức gần mục tiêu, monitoring và giới hạn lưu lượng | Khoảng tải cao nhất vẫn chưa được xác minh |

### 8.3. Rủi ro không được xóa bằng cách đổi trạng thái

Đánh dấu `Excluded` không làm giảm rủi ro kỹ thuật. Chỉ phương án giảm thiểu thực tế, bằng chứng bổ sung hoặc thay đổi phạm vi mới có thể thay đổi đánh giá rủi ro.

## 9. Quyết định loại trừ và phê duyệt

Người viết test có thể đề xuất loại trừ, nhưng không phải lúc nào cũng có thẩm quyền chấp nhận rủi ro còn lại. Quyền phê duyệt nên thuộc người chịu trách nhiệm cho sản phẩm, chất lượng, an toàn hoặc compliance theo quy trình tổ chức.

### 9.1. Vai trò thường tham gia

- **Test designer/QA:** mô tả test condition, bằng chứng không khả thi và phương án thay thế.
- **Technical owner:** xác nhận giới hạn kỹ thuật, kiến trúc và khả năng tạo môi trường.
- **Product/business owner:** xác nhận tác động tới yêu cầu và trải nghiệm người dùng.
- **Risk owner:** chấp nhận hoặc từ chối rủi ro còn lại.
- **Security/safety/compliance owner:** xem xét nếu có ràng buộc pháp lý, dữ liệu hoặc an toàn.
- **Release owner:** xem xét rủi ro trong quyết định phát hành.

Một người có thể giữ nhiều vai trò tùy tổ chức, nhưng cần xác định rõ ai đề xuất, ai xác nhận và ai chấp nhận rủi ro.

### 9.2. Nội dung phê duyệt

- Phạm vi test condition được loại trừ.
- Lý do và bằng chứng.
- Coverage còn thiếu.
- Rủi ro và tác động.
- Phương án giảm thiểu hoặc kiểm soát bù.
- Release/version áp dụng.
- Ngày quyết định và thời hạn xem xét lại.
- Người phê duyệt và người chịu trách nhiệm.

### 9.3. Không dùng phê duyệt để hợp thức hóa thiếu bằng chứng

Một chữ ký không biến lý do mơ hồ thành căn cứ kỹ thuật. Hồ sơ cần đủ thông tin để người phê duyệt hiểu điều gì chưa được xác minh và hậu quả có thể xảy ra.

## 10. Điều kiện đưa test trở lại kế hoạch

Loại trừ nên có điều kiện xem xét lại. Nếu không, một quyết định tạm thời có thể tồn tại vô thời hạn và trở thành khoảng trống không ai sở hữu.

### 10.1. Trigger xem xét lại

- Thiết bị hoặc môi trường mục tiêu đã sẵn sàng.
- Nhà cung cấp mở sandbox hoặc cung cấp contract mới.
- Có test hook, observability hoặc dữ liệu fixture mới.
- Kiến trúc hoặc requirement thay đổi.
- Rủi ro sản phẩm tăng sau incident hoặc thay đổi exposure.
- Sắp phát hành phiên bản lớn hoặc thay đổi thành phần liên quan.
- Biện pháp thay thế không còn đủ tin cậy.
- Đến ngày review đã ghi trong quyết định.

### 10.2. Re-entry criteria

Khi điều kiện được đáp ứng:

1. Xác nhận test condition và expected result còn đúng.
2. Kiểm tra lại môi trường, dữ liệu và quyền.
3. Đánh giá lại phương án thay thế.
4. Cập nhật trạng thái từ Excluded/Deferred sang Planned hoặc Ready theo workflow.
5. Thực thi test và lưu kết quả.
6. Cập nhật coverage và rủi ro còn lại.

Không xóa lịch sử quyết định loại trừ; lưu lại để truy vết vì sao trước đây test không được thực hiện.

## 11. Tác động tới báo cáo coverage

Coverage phải phản ánh phần yêu cầu đã được xác minh, không chỉ số lượng test có trạng thái cuối.

### 11.1. Không tính test bị loại trừ là passed

Ví dụ có 20 test condition được thiết kế:

- 14 passed.
- 2 failed.
- 1 blocked.
- 1 deferred.
- 1 excluded.
- 1 not run.

Không được báo 15/20 pass bằng cách gộp excluded vào passed. Báo cáo cần giữ các nhóm riêng và giải thích mẫu số của bất kỳ tỷ lệ nào.

### 11.2. Phân biệt test count và requirement coverage

Một requirement có thể có nhiều test condition. Nếu một test bị loại nhưng requirement vẫn được kiểm tra bởi test khác, requirement có thể vẫn được bao phủ cho một số thuộc tính. Tuy nhiên, test condition bị loại vẫn cần được ghi và coverage chi tiết không được che khuất.

Ví dụ:

| Requirement | Test condition | Kết quả | Coverage diễn giải |
|---|---|---|---|
| REQ-REC-01 | Process crash trước commit | Passed | Đã xác minh rollback/recovery trong điều kiện này |
| REQ-REC-01 | Process crash ngay sau commit | Passed bằng integration test | Đã xác minh durability trong môi trường test |
| REQ-REC-01 | Mất điện vật lý khi ghi | Excluded | Chưa xác minh đặc tính power-loss ở cấp thiết bị |

Không nên nói requirement được bao phủ hoàn toàn nếu còn một condition quan trọng chưa kiểm tra.

### 11.3. Công thức báo cáo cần minh bạch

Nếu báo tỷ lệ pass trên test đã chạy, có thể định nghĩa:

\[
\text{Pass Rate} = \frac{\text{Passed}}{\text{Passed} + \text{Failed}} \times 100\%
\]

Đây không phải tỷ lệ coverage của toàn bộ requirement. Cần báo riêng số blocked, deferred, excluded, not run và phạm vi requirement chưa được xác minh. Nếu tổ chức dùng công thức khác, phải nêu mẫu số và cách xử lý trạng thái rõ ràng.

### 11.4. Không dùng số lượng test làm đại diện duy nhất cho coverage

Loại trừ một test hiếm nhưng rủi ro cao có thể quan trọng hơn loại trừ nhiều test ít tác động. Báo cáo cần thể hiện risk coverage, requirement coverage và test execution status theo các chiều riêng.

## 12. Ví dụ chi tiết: loại trừ test mất điện vật lý

Giả sử requirement yêu cầu hệ thống không làm mất dữ liệu đã commit khi thiết bị mất điện đột ngột.

### 12.1. Test condition ban đầu

- Thiết bị mục tiêu đang ghi dữ liệu.
- Cắt nguồn điện vật lý ngay sau khi database báo commit.
- Khởi động lại thiết bị.
- Đọc lại dữ liệu và xác minh durability.

### 12.2. Lý do không khả thi trong release hiện tại

- Lab hiện tại không có thiết bị đóng cắt nguồn an toàn cho model mục tiêu.
- Thiết bị đang được dùng cho thử nghiệm khác và không thể dừng trong cửa sổ release.
- Việc cắt nguồn thủ công có nguy cơ làm hỏng thiết bị hoặc dữ liệu ngoài phạm vi test.

Không ghi “không có thiết bị” nếu lab thực tế có thiết bị nhưng thiếu bộ điều khiển an toàn. Mô tả đúng giới hạn.

### 12.3. Phương án thay thế

- Tiêm process crash ngay sau commit trong môi trường cô lập.
- Kiểm tra database durability và recovery sau restart process.
- Chạy fault injection mô phỏng lỗi ghi ở tầng ứng dụng.
- Review cấu hình storage và tài liệu bảo vệ nguồn nếu có.

### 12.4. Coverage và rủi ro còn lại

Các test thay thế kiểm tra được một số đường recovery của process/database. Chúng không chứng minh hành vi của thiết bị khi mất nguồn vật lý, đặc biệt là timing của controller, cache phần cứng và firmware.

### 12.5. Quyết định

- Trạng thái: Excluded cho đúng test condition power-loss vật lý trong release hiện tại.
- Requirement: vẫn nằm trong scope.
- Risk owner: người chịu trách nhiệm kỹ thuật hoặc an toàn được chỉ định.
- Mitigation: dùng test process crash và review thiết kế storage.
- Re-entry trigger: lab có thiết bị đóng cắt nguồn an toàn và có cửa sổ kiểm thử.
- Review date: ghi ngày cụ thể trong hồ sơ dự án.

## 13. Ví dụ: không thể test provider thật nhưng vẫn có test thay thế

Giả sử payment provider không cung cấp sandbox cho tình huống “đã thu tiền nhưng response bị mất”.

### 13.1. Phần có thể kiểm tra

- Mock provider có thể trả timeout sau khi ghi nhận một transaction reference giả lập.
- Ứng dụng phải tra cứu theo idempotency key trước khi retry.
- Không được tạo payment nội bộ trùng.
- Contract test có thể xác minh cấu trúc request/response và error mapping.

### 13.2. Phần chưa được chứng minh

- Provider thật xử lý idempotency key đúng như tài liệu trong tình huống mạng thực tế.
- Thời gian cập nhật trạng thái giao dịch của provider.
- Cách provider xử lý retry đồng thời hoặc response bị mất ở tầng gateway.

### 13.3. Ghi nhận

Không ghi “payment timeout đã test đầy đủ” chỉ vì mock trả timeout. Ghi rõ mock kiểm tra logic ứng dụng, contract test kiểm tra giao tiếp được công bố và hành vi provider thật vẫn là rủi ro chưa được xác minh.

## 14. Mẫu ghi nhận quyết định loại trừ

```markdown
## Exclusion ID: EXC-REC-01

- Requirement ID:
- Test case / test condition ID:
- Product/component/version:
- Release or scope:
- Proposed status: Excluded / Not applicable / Deferred / Blocked

### Scope of exclusion
- Exact condition not tested:
- Preconditions and environment:
- What remains in scope:
- What is explicitly not covered:

### Rationale and evidence
- Concrete reason:
- Attempts made to enable the test:
- Evidence/reference:
- Date and environment assessed:
- Technical owner:

### Alternatives and coverage
- Alternative methods considered:
- Alternative executed:
- Property verified by alternative:
- Limitations / partial coverage:
- No-substitute gap:

### Residual risk
- Failure scenario:
- Impact and exposure:
- Detectability:
- Compensating controls:
- Residual risk rating and rationale:

### Decision and review
- Proposed by:
- Technical confirmation:
- Risk acceptance owner:
- Approval/reference:
- Decision date:
- Re-entry trigger:
- Review date:
- Action owner:
```

## 15. Ma trận truy vết requirement, test và loại trừ

Một ma trận giúp người review thấy requirement nào được kiểm tra trực tiếp, kiểm tra thay thế hoặc chưa được xác minh.

| Requirement | Test condition | Test ID | Trạng thái | Phương pháp/bằng chứng | Gap hoặc rủi ro |
|---|---|---|---|---|---|
| REQ-REC-01 | Process crash trước commit | REC-01 | Passed | Fault injection + DB readback | Không |
| REQ-REC-01 | Process crash sau commit | REC-02 | Passed | Restart + readback | Không trong phạm vi đã test |
| REQ-REC-01 | Mất điện vật lý | REC-03 | Excluded | EXC-REC-01; lab thiếu bộ điều khiển an toàn | Chưa xác minh phần cứng |
| REQ-PAY-07 | Provider timeout sau khi xử lý | PAY-07A | Partially covered | Mock + idempotency test | Provider thật chưa được xác minh |
| REQ-PAY-07 | Contract response/error mapping | PAY-07B | Passed | Contract test | Không trong phạm vi contract |

### 15.1. Truy vết hai chiều

- Từ requirement đi tới test condition, test ID và trạng thái.
- Từ exclusion đi ngược tới requirement và rủi ro chịu ảnh hưởng.
- Từ phương án thay thế đi tới thuộc tính cụ thể đã được xác minh.
- Từ quyết định phê duyệt đi tới owner và thời hạn review.

Không để một exclusion record đứng riêng mà không liên kết tới requirement hoặc test condition. Nếu test condition không có requirement liên quan, cần xác định lý do tồn tại của nó trước khi loại trừ.

## 16. Quản lý thay đổi và lịch sử quyết định

Lý do loại trừ có thể thay đổi theo release, môi trường, thiết bị hoặc nhà cung cấp. Hồ sơ cần có lịch sử thay vì ghi đè mất quyết định trước.

Ghi nhận:

- Phiên bản sản phẩm và phạm vi release.
- Ngày đánh giá và ngày phê duyệt.
- Bằng chứng tại thời điểm quyết định.
- Trạng thái trước/sau khi thay đổi.
- Người thay đổi và lý do.
- Kết quả review lại.

Khi test được thực hiện thành công trong release sau, cập nhật trạng thái và liên kết kết quả mới. Giữ lịch sử exclusion để biết khoảng trống từng tồn tại và thời điểm được đóng.

### 16.1. Khi requirement thay đổi

Nếu requirement bị xóa, thay đổi hoặc giới hạn phạm vi, không tự động xóa exclusion record. Xác nhận requirement mới có thực sự làm test condition không còn áp dụng hay không. Nếu không còn áp dụng, ghi căn cứ `Not applicable` hoặc trạng thái tương ứng và giữ lịch sử.

### 16.2. Khi phương án thay thế thay đổi

Nếu simulator mới được chứng minh tương đương hơn, có thể cập nhật coverage của phần được xác minh. Nếu simulator không còn được hỗ trợ hoặc có defect, rủi ro cũ có thể tăng trở lại. Ghi rõ tác động và review lại quyết định.

## 17. Những sai lầm thường gặp

**Ghi “không khả thi” mà không có bằng chứng.** Đây chỉ là nhận định. Ghi môi trường, giới hạn, các cách đã thử và bằng chứng.

**Đánh dấu không áp dụng vì chưa có môi trường.** Thiếu môi trường là blocker hoặc lý do loại trừ, không chứng minh requirement không áp dụng.

**Xóa test khỏi danh sách.** Làm mất dấu vết coverage và rủi ro. Giữ test condition cùng trạng thái và exclusion ID.

**Coi mock là tương đương hoàn toàn với provider thật.** Mock kiểm tra logic ứng dụng, không chứng minh hành vi của provider. Ghi rõ giới hạn.

**Loại trừ toàn bộ requirement vì một test không chạy được.** Xem xét các test condition khác và phạm vi có thể xác minh.

**Dùng chi phí hoặc thời gian làm lý do không cần phê duyệt.** Đây là quyết định ưu tiên và rủi ro, cần owner có thẩm quyền chấp nhận.

**Gộp excluded vào passed hoặc coverage hoàn chỉnh.** Báo cáo phải tách trạng thái và mẫu số minh bạch.

**Không ghi rủi ro còn lại.** Người đọc không biết điều gì có thể xảy ra nếu hành vi chưa test có lỗi.

**Không có ngày review hoặc trigger tái đánh giá.** Loại trừ tạm thời có thể trở thành vĩnh viễn mà không ai nhận trách nhiệm.

**Phê duyệt không có owner.** Không rõ ai chấp nhận rủi ro hoặc ai phải theo dõi.

**Thay thế test trực tiếp bằng review tài liệu nhưng vẫn báo đã test.** Review tài liệu là bằng chứng hỗ trợ, không phải kết quả thực thi của test case.

## 18. Checklist review quyết định loại trừ

- Test condition và requirement liên quan có được định danh chính xác không?
- Đã phân biệt excluded, not applicable, blocked, deferred và not run chưa?
- Lý do có cụ thể, có thể kiểm tra và gắn với môi trường/phạm vi không?
- Có bằng chứng và ngày đánh giá không?
- Đã xem xét fixture, dữ liệu giả, simulator, test double, môi trường khác và test tầng thấp hơn chưa?
- Phạm vi loại trừ có hẹp nhất có thể không?
- Requirement còn được truy vết và các test condition khác có được giữ không?
- Phương án thay thế kiểm tra thuộc tính nào và giới hạn ra sao?
- Coverage trực tiếp, coverage một phần và bằng chứng hỗ trợ có được phân biệt không?
- Rủi ro còn lại, tác động và biện pháp giảm thiểu có được ghi không?
- Người có thẩm quyền chấp nhận rủi ro đã được xác định chưa?
- Quyết định có release/version, ngày và reference phê duyệt không?
- Có re-entry trigger, review date và action owner không?
- Báo cáo coverage có tách trạng thái excluded khỏi passed không?
- Lịch sử quyết định được giữ khi requirement hoặc môi trường thay đổi không?

## 19. Tự kiểm tra kiến thức

1. `Excluded` khác `Not applicable` ở điểm nào?
2. Vì sao thiếu sandbox thường không có nghĩa requirement không áp dụng?
3. Một mock provider timeout có chứng minh provider thật xử lý timeout đúng không?
4. Khi loại trừ một test condition, requirement liên quan có tự động bị loại khỏi coverage không?
5. Vì sao cần ghi residual risk và risk owner?
6. Một test bị hoãn vì thiếu môi trường nên dùng trạng thái nào?
7. Nếu simulator chỉ kiểm tra logic ứng dụng mà không mô phỏng timing phần cứng, coverage cần được mô tả thế nào?
8. Điều gì cần xảy ra khi điều kiện làm test trở nên khả thi đã xuất hiện?

**Gợi ý trả lời:**

1. Excluded là quyết định không thực hiện test condition trong phạm vi xác định; Not applicable là điều kiện không thuộc sản phẩm/cấu hình/yêu cầu với căn cứ rõ.
2. Vì sandbox là điều kiện thực thi; requirement vẫn có thể áp dụng và cần phương án thay thế hoặc quyết định loại trừ có quản lý.
3. Không. Mock xác minh logic ứng dụng khi nhận timeout; không chứng minh provider thật đã xử lý giao dịch hoặc idempotency đúng.
4. Không. Các test condition khác có thể vẫn bao phủ một phần hoặc toàn bộ thuộc tính; cần truy vết và mô tả coverage chính xác.
5. Vì hành vi chưa xác minh vẫn có thể gây hậu quả; cần biết ai chấp nhận và theo dõi rủi ro đó.
6. Deferred nếu đã có kế hoạch chạy sau; Blocked nếu đang chờ điều kiện tạm thời mà chưa quyết định chuyển lịch. Không đánh dấu Passed.
7. Ghi Partially covered; nêu rõ logic ứng dụng đã kiểm tra và hành vi timing/phần cứng còn chưa xác minh.
8. Review lại phạm vi và expected result, chuẩn bị môi trường, chuyển test về Planned/Ready, thực thi và cập nhật coverage/rủi ro mà vẫn giữ lịch sử exclusion.

## 20. Ghi nhớ khi loại trừ trường hợp không khả thi

- Loại trừ là quyết định có ảnh hưởng tới coverage và rủi ro, không phải thao tác xóa test.
- Phân biệt rõ Excluded, Not applicable, Blocked, Deferred, Not run, Failed và Partially covered.
- Ghi chính xác test condition, phạm vi, lý do và bằng chứng.
- Trước khi loại trừ, xem xét môi trường khác, fixture, simulator, test double, contract test và phương pháp thay thế.
- Không loại trừ requirement chỉ vì một cách kiểm thử trực tiếp không khả thi.
- Mô tả phần được xác minh và phần còn bỏ ngỏ; không phóng đại coverage thay thế.
- Đánh giá residual risk, biện pháp giảm thiểu và người có thẩm quyền chấp nhận.
- Ghi release/version, quyết định, owner, review date và re-entry trigger.
- Không tính test excluded là passed; báo cáo trạng thái và mẫu số coverage minh bạch.
- Giữ lịch sử và đưa test trở lại kế hoạch khi điều kiện trở nên khả thi.
