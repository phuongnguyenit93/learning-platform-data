# Quản lý phiên kiểm thử khám phá với mục tiêu và ghi chú

Kiểm thử khám phá (exploratory testing) là cách kiểm thử trong đó người kiểm thử đồng thời học về sản phẩm, thiết kế và thực hiện phép thử, quan sát kết quả rồi điều chỉnh hướng khám phá dựa trên bằng chứng mới. Hoạt động này đặc biệt hữu ích khi tính năng mới, yêu cầu còn chưa rõ, rủi ro chưa được hiểu đầy đủ hoặc các kịch bản cố định chưa bao phủ được cách người dùng thực sự tương tác.

Một phiên kiểm thử khám phá hiệu quả không phải là thao tác ngẫu nhiên trên ứng dụng. Phiên cần có mục tiêu rõ, phạm vi, giới hạn thời gian, dữ liệu và môi trường được ghi nhận, cùng ghi chú đủ để người khác hiểu đã thử điều gì và phát hiện gì. Quản lý phiên tốt giúp nhóm vừa giữ được tính linh hoạt của khám phá, vừa có thể đánh giá tiến độ, truy vết lỗi và tiếp tục công việc ở phiên sau.

**Phiên kiểm thử khám phá** là một khoảng thời gian được dành cho một mục tiêu hoặc charter cụ thể. Người kiểm thử sử dụng hiểu biết hiện tại để chọn phép thử, ghi lại quan sát, đặt câu hỏi và điều chỉnh hướng đi. Kết quả không chỉ là PASS hoặc FAIL; nó còn có thể là giả thuyết được xác nhận, rủi ro mới, câu hỏi cần làm rõ, vùng chưa được khám phá hoặc defect cần tái hiện.

Bài học này trình bày cách lập charter, chuẩn bị phiên, quản lý timebox, ghi chú có cấu trúc, thu thập bằng chứng, tổng kết phiên và liên kết kết quả với defect hoặc các phiên tiếp theo.

Sau bài học, người học có thể:

- Giải thích mục đích và đặc điểm của kiểm thử khám phá.
- Phân biệt phiên khám phá có mục tiêu với kiểm thử tùy hứng hoặc chạy theo kịch bản cố định.
- Viết charter rõ mục tiêu, phạm vi, rủi ro và câu hỏi cần trả lời.
- Chuẩn bị môi trường, dữ liệu, tài khoản và điều kiện trước phiên.
- Điều phối một phiên theo timebox mà vẫn thích ứng với phát hiện mới.
- Ghi lại thao tác, dữ liệu, kết quả, quan sát và giả thuyết một cách có ích.
- Thu thập bằng chứng và tạo báo cáo defect có thể tái hiện.
- Tổ chức debrief, đánh giá độ bao phủ và lên kế hoạch cho phiên tiếp theo.
- Quản lý nhiều phiên khám phá để giảm trùng lặp và tăng khả năng truy vết.

## 1. Vai trò của kiểm thử khám phá

### 1.1. Kiểm thử khám phá là gì?

Trong kiểm thử khám phá, thiết kế test, thực thi test và học về hệ thống diễn ra song song. Người kiểm thử không nhất thiết phải biết trước mọi bước. Thay vào đó, họ bắt đầu từ mục tiêu và hiểu biết ban đầu, sau đó dùng kết quả quan sát được để quyết định phép thử kế tiếp.

Ví dụ, khi khám phá luồng thanh toán, người kiểm thử có thể bắt đầu bằng một giao dịch bình thường, sau đó thử thay đổi giỏ hàng trong lúc chờ, làm mới trang, gửi thao tác hai lần hoặc ngắt kết nối. Mỗi kết quả tạo thêm thông tin về cách hệ thống xử lý trạng thái, đồng bộ và lỗi.

Kiểm thử khám phá có thể tìm ra:

- Luồng nghiệp vụ chưa được mô tả trong test case.
- Tình huống biên phát sinh từ cách kết hợp thao tác.
- Vấn đề về khả năng sử dụng hoặc thông điệp gây hiểu nhầm.
- Trạng thái không nhất quán giữa giao diện, API và dữ liệu.
- Lỗi chỉ xuất hiện sau một chuỗi thao tác.
- Giả định sai trong yêu cầu, thiết kế hoặc test automation.
- Rủi ro chưa được nhận diện trước khi triển khai.

### 1.2. Phân biệt exploratory, ad hoc và scripted testing

| Cách tiếp cận | Đặc điểm | Điểm mạnh | Hạn chế |
|---|---|---|---|
| Scripted testing | Bước và expected result được xác định trước | Dễ lặp lại, phù hợp hồi quy và kiểm tra quy tắc ổn định | Có thể bỏ sót tình huống ngoài kịch bản |
| Exploratory testing | Thiết kế và thực thi được điều chỉnh trong khi học về hệ thống | Linh hoạt, tìm tình huống bất ngờ và kiểm tra giả thuyết | Cần ghi chú và quản lý phiên để kết quả không phụ thuộc trí nhớ |
| Ad hoc testing | Thao tác không có mục tiêu hoặc cấu trúc được ghi nhận rõ | Có thể nhanh chóng phát hiện điều bất thường | Khó đánh giá phạm vi, tái hiện và chứng minh đã kiểm tra điều gì |

Exploratory testing có thể có kế hoạch và ghi chú mà không cần khóa cứng từng bước. Ad hoc testing đôi khi phát hiện được lỗi, nhưng khó chứng minh độ bao phủ hoặc tiếp tục có hệ thống. Scripted testing và exploratory testing bổ sung cho nhau: kịch bản ổn định phù hợp hồi quy, còn khám phá giúp phát hiện rủi ro mới và cải thiện kịch bản sau này.

### 1.3. Session-based test management

Session-Based Test Management (SBTM) tổ chức kiểm thử khám phá thành các phiên có timebox, charter, ghi chú và debrief. Mỗi phiên có thể do một người thực hiện hoặc hai người phối hợp.

SBTM giúp trả lời:

- Phiên này được thực hiện để tìm hiểu hoặc xác minh điều gì?
- Người kiểm thử đã dành thời gian vào phạm vi nào?
- Những thao tác và dữ liệu nào đã được sử dụng?
- Phát hiện nào đã được xác nhận, phát hiện nào còn là giả thuyết?
- Còn rủi ro hoặc câu hỏi nào chưa được giải quyết?
- Phiên tiếp theo nên tiếp tục ở đâu?

SBTM không biến mọi phiên thành một kịch bản cố định. Nó tạo khung quản lý để người kiểm thử có thể thay đổi hướng khám phá mà vẫn giữ mục tiêu và bằng chứng.

## 2. Thiết kế charter cho phiên khám phá

Charter là mô tả ngắn về mục tiêu khám phá và phạm vi cần tập trung. Charter giúp người kiểm thử hiểu vì sao phiên được thực hiện và đâu là giới hạn hợp lý.

### 2.1. Thành phần của charter

Một charter nên có:

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Mã phiên hoặc charter ID | Làm sao liên kết với kế hoạch và báo cáo? | EXP-CHECKOUT-012 |
| Mục tiêu | Muốn học hoặc xác minh điều gì? | Khám phá khả năng phục hồi khi thanh toán bị gián đoạn |
| Đối tượng | Thành phần hoặc luồng nào được kiểm tra? | Trang thanh toán, API tạo giao dịch |
| Phạm vi | Những trạng thái và hành vi nào được bao gồm? | Chờ thanh toán, gửi lại, quay lại trang |
| Ngoài phạm vi | Điều gì không được kiểm tra trong phiên này? | Đánh giá tải lớn và kiểm thử bảo mật chuyên sâu |
| Rủi ro/câu hỏi | Điều gì có thể sai hoặc chưa rõ? | Có tạo hai giao dịch khi người dùng gửi lặp không? |
| Dữ liệu và điều kiện | Cần tài khoản, quyền và dữ liệu nào? | Tenant QA, đơn hàng sandbox |
| Timebox | Phiên kéo dài bao lâu? | 60 phút |
| Bằng chứng | Cần ghi nhận gì? | Run ID, order ID, log, ảnh và ghi chú |

Charter nên đủ cụ thể để định hướng, nhưng không quá chi tiết tới mức trở thành danh sách thao tác cố định. Nếu charter chứa toàn bộ bước và expected result cho mọi trường hợp, nó có thể phù hợp với scripted test hơn.

### 2.2. Viết mục tiêu có thể hành động

Mục tiêu chung chung như “kiểm tra thanh toán” khó giúp người kiểm thử chọn phép thử. Hãy viết mục tiêu dưới dạng một câu hỏi hoặc rủi ro cụ thể.

Ví dụ:

- Khám phá cách giỏ hàng phản ứng khi số lượng sản phẩm thay đổi trong lúc trang thanh toán đang mở.
- Tìm hiểu cách API xử lý yêu cầu tạo đơn lặp khi mạng chậm.
- Xác minh thông báo và trạng thái hiển thị khi giao dịch bị từ chối.
- Khám phá sự nhất quán giữa trạng thái giao dịch và trạng thái đơn hàng sau khi người dùng quay lại trang.
- Tìm các trường hợp người dùng có thể nhìn thấy dữ liệu thuộc tenant khác.

Một mục tiêu tốt chỉ rõ hành vi cần hiểu, nhưng cho phép người kiểm thử lựa chọn các đường đi mới khi có phát hiện.

### 2.3. Xác định phạm vi và ranh giới

Charter cần nêu rõ:

- Chức năng, thành phần hoặc persona được khám phá.
- Vai trò người dùng và tenant.
- Môi trường và phiên bản ứng dụng.
- Dữ liệu được phép tạo hoặc thay đổi.
- Các tích hợp thật, sandbox hoặc mock.
- Những thao tác có tác động không được thực hiện.
- Điều kiện cần dừng hoặc chuyển sang người có thẩm quyền.

Với môi trường dùng chung, cần tránh thao tác có thể gửi thông báo thật, tạo giao dịch thật, xóa dữ liệu của người khác hoặc thay đổi cấu hình ngoài phạm vi. Nếu phát hiện rủi ro cần kiểm tra ở môi trường khác, ghi nhận và đề xuất phiên riêng thay vì tự mở rộng quyền.

### 2.4. Ví dụ charter hoàn chỉnh

~~~yaml
charter_id: EXP-CHECKOUT-012
title: Khám phá phục hồi thanh toán khi kết nối gián đoạn
objective: >
  Tìm hiểu cách ứng dụng giữ trạng thái đơn hàng và giao dịch
  khi người dùng mất kết nối hoặc gửi yêu cầu thanh toán lặp.
target:
  application: checkout
  build: build-1842
  environment: staging
scope:
  - trạng thái đang chờ thanh toán
  - gửi xác nhận nhiều lần
  - làm mới hoặc quay lại trang
  - kết quả giao dịch sandbox
out_of_scope:
  - kiểm thử tải lớn
  - giao dịch với nhà cung cấp thật
risks:
  - tạo giao dịch trùng
  - đơn hàng và giao dịch không nhất quán
  - người dùng không biết kết quả cuối
data:
  tenant: qa-tenant
  order_fixture: checkout-pending-v3
timebox_minutes: 60
evidence:
  - session_notes
  - order_id
  - correlation_id
  - sanitized_logs
~~~

Đây là ví dụ minh họa. Tên trường và định dạng có thể thay đổi theo công cụ quản lý kiểm thử của nhóm.

## 3. Lập kế hoạch và chuẩn bị phiên

Một phiên khám phá cần chuẩn bị đủ để người kiểm thử có thể tập trung vào hành vi sản phẩm thay vì mất phần lớn thời gian xử lý môi trường.

### 3.1. Xác định bối cảnh trước phiên

Trước khi bắt đầu, ghi nhận:

- Build, commit hoặc phiên bản ứng dụng.
- Môi trường, URL và khu vực triển khai.
- Trình duyệt, hệ điều hành hoặc thiết bị nếu liên quan.
- Tài khoản, vai trò, tenant và quyền.
- Dữ liệu ban đầu và trạng thái các đối tượng.
- Feature flag và cấu hình ảnh hưởng tới luồng.
- Tình trạng các dịch vụ phụ thuộc.
- Các defect hoặc thay đổi gần đây liên quan tới charter.

Nếu môi trường hoặc build thay đổi giữa phiên, ghi thời điểm và phần công việc bị ảnh hưởng. Không gộp kết quả từ hai build thành một kết luận mà không phân biệt.

### 3.2. Chuẩn bị dữ liệu

Dữ liệu cần phù hợp với mục tiêu và có thể tái tạo. Ưu tiên fixture hoặc dữ liệu tổng hợp có mã riêng cho phiên.

Ví dụ với luồng thanh toán:

- Một đơn hàng chưa thanh toán.
- Một đơn hàng đã thanh toán.
- Một đơn hàng có mã giảm giá.
- Một tài khoản có quyền khách hàng.
- Một tài khoản có quyền quản trị để kiểm tra ranh giới quyền nếu charter cho phép.

Ghi mã đối tượng thay vì sao chép thông tin cá nhân vào ghi chú. Dùng sandbox hoặc mock cho tích hợp có tác động bên ngoài. Sau phiên, dọn dữ liệu theo chính sách và giữ lại mã tham chiếu cần cho điều tra.

### 3.3. Kiểm tra điều kiện sẵn sàng

Có thể dùng một preflight ngắn:

- Ứng dụng và endpoint chính truy cập được.
- Đúng build đã được triển khai.
- Tài khoản có quyền cần thiết.
- Dữ liệu ban đầu tồn tại và ở đúng trạng thái.
- Các phụ thuộc cần cho charter đang sẵn sàng.
- Log hoặc trace có thể truy xuất.
- Không có thay đổi môi trường đang diễn ra làm kết quả thiếu ổn định.

Nếu điều kiện tiên quyết không đạt, ghi phiên ở trạng thái BLOCKED hoặc dừng phần phụ thuộc. Không coi thời gian chờ môi trường là thời gian khám phá sản phẩm.

### 3.4. Phân bổ timebox

Timebox là khoảng thời gian dự kiến cho phiên. Một phiên 60 phút có thể phân bổ tham khảo:

| Hoạt động | Thời gian | Mục đích |
|---|---:|---|
| Brief và preflight | 5 phút | Xác nhận charter, build, dữ liệu và môi trường |
| Khám phá chính | 40 phút | Thực hiện phép thử, quan sát và điều chỉnh hướng |
| Ghi nhận phát hiện | 10 phút | Bổ sung bằng chứng, bước tái hiện và câu hỏi |
| Debrief | 5 phút | Tổng kết, đánh giá rủi ro và quyết định tiếp theo |

Đây không phải tỷ lệ bắt buộc. Với phiên ngắn hoặc tính năng phức tạp, có thể thay đổi phân bổ. Hãy dành thời gian để ghi chú trong lúc khám phá thay vì đợi tới cuối phiên mới cố nhớ lại toàn bộ.

## 4. Thực hiện phiên khám phá có định hướng

### 4.1. Vòng lặp khám phá

Một vòng lặp hữu ích gồm:

1. **Đặt câu hỏi:** điều gì cần tìm hiểu hoặc có thể sai?
2. **Chọn phép thử:** thao tác nào giúp kiểm tra giả thuyết?
3. **Thực thi:** dùng dữ liệu và điều kiện đã ghi nhận.
4. **Quan sát:** ghi lại kết quả thực tế, phản hồi và trạng thái.
5. **Diễn giải:** kết quả xác nhận hay bác bỏ giả thuyết nào?
6. **Điều chỉnh:** chọn bước tiếp theo dựa trên thông tin vừa học.

~~~mermaid
flowchart TD
    A[Charter và câu hỏi khám phá] --> B[Chọn phép thử]
    B --> C[Thực hiện thao tác]
    C --> D[Quan sát và ghi chú]
    D --> E{Có phát hiện mới?}
    E -->|Có| F[Đánh giá rủi ro và giả thuyết]
    F --> G[Điều chỉnh hướng khám phá]
    G --> B
    E -->|Không| H[Thử biến thể hoặc vùng lân cận]
    H --> B
    D --> I{Hết timebox hoặc cần dừng?}
    I -->|Chưa| E
    I -->|Có| J[Debrief và báo cáo]
~~~

### 4.2. Dùng heuristic để mở rộng khám phá

Heuristic là gợi ý giúp người kiểm thử chọn hướng thử tiếp theo. Nó không phải quy tắc bắt buộc hoặc bằng chứng rằng đã bao phủ hết.

Một số hướng có thể dùng:

- **Thay đổi dữ liệu:** rỗng, rất dài, ký tự đặc biệt, giá trị biên, trùng lặp.
- **Thay đổi trình tự:** bỏ qua bước, quay lại, làm mới, gửi lặp, thao tác nhanh.
- **Thay đổi trạng thái:** đối tượng mới tạo, đang xử lý, hoàn tất, bị hủy hoặc hết hạn.
- **Thay đổi vai trò:** người dùng hợp lệ, không đủ quyền, tài khoản bị khóa.
- **Gián đoạn:** mất mạng, timeout, dịch vụ phụ thuộc chậm hoặc phản hồi lỗi.
- **Tính nhất quán:** so sánh UI, API, log và trạng thái dữ liệu.
- **Khả năng phục hồi:** thử lại, mở lại phiên, tiếp tục sau lỗi.
- **Khả năng sử dụng:** thông báo, điều hướng, khả năng hiểu trạng thái và cách khắc phục.

Chọn heuristic theo rủi ro và mục tiêu charter. Không cần thử tất cả trong một phiên.

### 4.3. Quản lý thay đổi hướng khám phá

Khám phá thường phát hiện vấn đề nằm ngoài phạm vi ban đầu. Khi đó:

- Nếu phát hiện liên quan trực tiếp và giúp trả lời mục tiêu charter, tiếp tục trong timebox.
- Nếu phát hiện mở ra một chủ đề lớn khác, ghi lại và tạo charter hoặc phiên tiếp theo.
- Nếu phát hiện có nguy cơ bảo mật hoặc tác động dữ liệu, dừng thao tác có rủi ro và báo người phụ trách.
- Nếu môi trường không còn phù hợp, đánh dấu thời điểm và trạng thái phiên trước khi tiếp tục ở môi trường khác.

Ghi rõ lý do đổi hướng. Điều này giúp debrief phân biệt thời gian dành cho charter ban đầu với công việc phát sinh.

### 4.4. Pair testing và phối hợp nhóm

Hai người có thể cùng tham gia một phiên: một người điều khiển thao tác, người còn lại quan sát, đặt câu hỏi và ghi chú. Có thể đổi vai theo từng khoảng thời gian.

Pair testing hữu ích khi:

- Luồng nghiệp vụ phức tạp.
- Cần kết hợp kiến thức domain và kỹ thuật.
- Cần quan sát hành vi UI cùng request/response.
- Rủi ro cao và cần một người kiểm tra chéo giả thuyết.

Nếu nhiều người chạy các phiên độc lập, cần chia charter hoặc phạm vi rõ để tránh trùng lặp. Dùng chung session ID hoặc liên kết các phiên nếu chúng là một hoạt động phối hợp.

## 5. Ghi chú trong phiên kiểm thử

Ghi chú là sản phẩm quan trọng của phiên khám phá. Nó giúp người khác hiểu đã thực hiện gì, điều gì được quan sát và còn điều gì chưa rõ.

### 5.1. Phân biệt sự kiện, quan sát và diễn giải

Không gộp những gì nhìn thấy với giả thuyết về nguyên nhân.

| Loại ghi chú | Nội dung | Ví dụ |
|---|---|---|
| Action | Thao tác đã thực hiện | Nhấn xác nhận thanh toán hai lần khi spinner còn hiển thị |
| Observation | Điều quan sát trực tiếp | UI hiển thị một mã đơn, API log ghi nhận hai request |
| Interpretation | Cách hiểu tạm thời | Có thể có cơ chế chống gửi lặp ở UI nhưng chưa đủ ở backend |
| Question | Điều chưa biết | Hai request có tạo hai giao dịch ở nhà cung cấp không? |
| Evidence | Dữ liệu hỗ trợ | order ID, correlation ID, timestamp, ảnh hoặc log đã lọc |

Cách ghi này giúp tránh biến suy đoán thành sự thật. Nếu chưa xác minh được nguyên nhân, hãy dùng từ như “có thể”, “nghi ngờ” hoặc “cần kiểm tra thêm”.

### 5.2. Ghi chú tối thiểu cho mỗi phép thử

Một ghi chú có ích nên có:

- Thời điểm hoặc thứ tự thao tác.
- Dữ liệu và trạng thái ban đầu.
- Hành động đã thực hiện.
- Kết quả thực tế.
- Kết quả mong đợi nếu đã xác định.
- Bằng chứng hoặc mã tham chiếu.
- Giả thuyết hoặc câu hỏi phát sinh.
- Quyết định tiếp theo.

Không cần ghi từng cú nhấp nếu nó không giúp tái hiện hoặc hiểu phát hiện. Tập trung vào các thao tác tạo ra thay đổi trạng thái, điều kiện bất thường và kết quả đáng chú ý.

### 5.3. Mẫu ghi chú theo thời gian

~~~text
Session ID: EXP-CHECKOUT-012
Charter: Khám phá phục hồi thanh toán khi kết nối gián đoạn
Build: build-1842
Environment: staging
Tester: qa-session-02
Timebox: 60 phút

09:05 - Preflight PASS. Dùng đơn hàng test order-qa-012 ở trạng thái PENDING.
09:12 - Action: gửi xác nhận thanh toán một lần.
       Observation: UI hiển thị đang xử lý; API trả request ID req-81.
09:14 - Action: gửi lại khi UI vẫn đang xử lý.
       Observation: UI vẫn hiển thị một đơn; log có req-81 và req-82.
       Question: backend có tạo hai giao dịch hay không?
09:18 - Action: kiểm tra trạng thái đơn và giao dịch sandbox.
       Observation: một giao dịch được ghi nhận; chưa kiểm tra được callback đến muộn.
09:25 - Hypothesis: idempotency có thể được áp dụng ở API.
       Next: thử callback trùng và retry sau timeout.
09:42 - Finding: callback trùng không đổi trạng thái đơn; lưu correlation ID.
09:55 - Debrief: một câu hỏi còn mở về callback đến sau khi đơn bị hủy.
~~~

Đây là ghi chú minh họa. Trong môi trường thật, không đưa token, dữ liệu cá nhân hoặc nội dung thanh toán thật vào ghi chú. Dùng ID giả lập và tham chiếu tới artifact đã được lọc an toàn.

### 5.4. Ghi chú có cấu trúc và mức chi tiết

Có thể dùng bảng hoặc template để thống nhất cách ghi giữa nhiều người:

| Trường | Ý nghĩa |
|---|---|
| Session ID | Nhận diện phiên |
| Charter ID | Mục tiêu phiên |
| Build/environment | Điều kiện thực thi |
| Start/end | Thời gian phiên |
| Action log | Thao tác theo thứ tự |
| Observations | Kết quả quan sát |
| Findings | Phát hiện đã xác nhận |
| Questions | Câu hỏi còn mở |
| Evidence refs | Ảnh, log, trace, dữ liệu tham chiếu |
| Defect links | Lỗi được tạo hoặc liên kết |
| Follow-up | Việc cần làm tiếp |

Mức chi tiết nên đủ để tái hiện các phát hiện quan trọng nhưng không biến ghi chú thành bản ghi thao tác dư thừa. Hãy ưu tiên thông tin có khả năng làm thay đổi kết luận hoặc hướng điều tra.

## 6. Thu thập bằng chứng và quản lý defect

### 6.1. Bằng chứng cần thiết

Tùy phát hiện, bằng chứng có thể gồm:

- Ảnh chụp hoặc video màn hình.
- Request/response đã lọc thông tin nhạy cảm.
- Log và trace theo correlation ID.
- ID đối tượng, trạng thái dữ liệu và timestamp.
- Phiên bản build, môi trường và cấu hình.
- Kết quả so sánh expected/actual.
- Ghi chú thao tác và điều kiện tái hiện.

Không thu thập nhiều dữ liệu hơn mức cần thiết. Bằng chứng phải có thể liên kết với session ID và giữ ngữ cảnh về build, môi trường và dữ liệu.

### 6.2. Khi nào tạo defect?

Tạo defect khi có đủ thông tin cho thấy hành vi thực tế không đáp ứng yêu cầu, tiêu chí chấp nhận hoặc hợp đồng đã xác định. Nếu mới có một dấu hiệu chưa rõ, ghi thành observation hoặc investigation item trước khi kết luận.

Một defect từ phiên khám phá nên có:

1. Tiêu đề mô tả hành vi sai và điều kiện.
2. Môi trường, build và cấu hình.
3. Tài khoản/role hoặc fixture ID đã được làm sạch.
4. Điều kiện tiên quyết.
5. Các bước tái hiện theo thứ tự.
6. Expected result và actual result.
7. Bằng chứng, timestamp và correlation ID.
8. Tác động và mức độ nghiêm trọng nếu đã đánh giá.
9. Session ID và Charter ID liên quan.

### 6.3. Tái hiện phát hiện

Sau khi tìm thấy hành vi bất thường, hãy thử thu hẹp điều kiện:

- Lặp lại với cùng dữ liệu và build.
- Giảm số bước tới chuỗi tối thiểu có thể tái hiện.
- Thay đổi từng yếu tố một.
- Kiểm tra trên môi trường hoặc vai trò khác nếu phạm vi cho phép.
- Ghi nhận tần suất xuất hiện và điều kiện không tái hiện được.

Không nên thay đổi nhiều yếu tố cùng lúc vì sẽ khó biết điều kiện nào tạo ra lỗi. Nếu lỗi không tái hiện ổn định, ghi rõ số lần thử, điều kiện và bằng chứng; không tự kết luận là flaky nếu chưa có đủ dữ liệu.

### 6.4. Bảo vệ dữ liệu trong bằng chứng

Ảnh chụp, log và video có thể vô tình chứa thông tin cá nhân hoặc secret. Trước khi đính kèm:

- Che token, cookie, mật khẩu và khóa truy cập.
- Dùng dữ liệu tổng hợp hoặc đã ẩn danh.
- Cắt bỏ thông tin cá nhân không liên quan.
- Không ghi thông tin thanh toán thật.
- Lưu artifact ở nơi có phân quyền và thời hạn phù hợp.

## 7. Debrief sau phiên

Debrief là cuộc trao đổi ngắn để tổng kết phiên, xác nhận phát hiện và quyết định bước tiếp theo. Nó giúp kết quả khám phá trở thành thông tin có thể sử dụng cho nhóm.

### 7.1. Nội dung debrief

Một debrief có thể trả lời:

- Charter ban đầu đã được xử lý tới đâu?
- Người kiểm thử đã khám phá những khu vực nào?
- Phát hiện quan trọng nhất là gì?
- Có defect mới hoặc defect cũ được tái hiện không?
- Giả thuyết nào đã được xác nhận hoặc bác bỏ?
- Rủi ro nào còn chưa được kiểm tra?
- Có vấn đề môi trường, dữ liệu hoặc công cụ ảnh hưởng kết quả không?
- Phiên tiếp theo nên tiếp tục ở đâu?

Debrief không nên chỉ đếm số lỗi. Một phiên không tìm thấy defect vẫn có thể hữu ích nếu nó làm rõ giả định, xác nhận hành vi hoặc thu hẹp rủi ro.

### 7.2. Đánh giá kết quả charter

Có thể dùng các trạng thái:

- **Completed:** mục tiêu phiên đã được xử lý đủ theo phạm vi.
- **Partially completed:** đã khám phá một phần nhưng còn mục tiêu quan trọng.
- **Blocked:** không thể tiếp tục do môi trường, dữ liệu, quyền hoặc phụ thuộc.
- **Stopped:** phiên dừng sớm vì rủi ro, sự cố hoặc thay đổi ưu tiên.
- **Extended:** cần thêm phiên hoặc timebox khác.

Không dùng Completed để hàm ý toàn bộ tính năng đã được kiểm thử. Trạng thái chỉ mô tả charter và phạm vi của phiên.

### 7.3. Tách kết quả và thời gian

Ghi thời gian theo nhóm nếu cần đánh giá hiệu quả:

| Nhóm thời gian | Ý nghĩa |
|---|---|
| Setup/preflight | Chuẩn bị môi trường, dữ liệu và tài khoản |
| Test execution | Khám phá và thực hiện phép thử |
| Investigation | Thu hẹp và xác minh phát hiện |
| Note/evidence | Ghi chú, chụp và liên kết bằng chứng |
| Debrief | Tổng kết và quyết định follow-up |
| Blocked time | Thời gian bị gián đoạn bởi môi trường hoặc phụ thuộc |

Blocked time không nên bị tính như thời gian khám phá sản phẩm khi đánh giá độ bao phủ. Tuy nhiên, nó là dữ liệu hữu ích để cải thiện quy trình chuẩn bị môi trường.

## 8. Quản lý nhiều phiên và tránh trùng lặp

Một tính năng có thể cần nhiều phiên khám phá theo vai trò, luồng hoặc loại rủi ro. Cần tổ chức các phiên sao cho chúng bổ sung thông tin cho nhau.

### 8.1. Phân chia charter

Có thể chia theo:

- Luồng nghiệp vụ: tạo, cập nhật, hủy, hoàn tất.
- Persona hoặc vai trò: khách hàng, quản trị, nhân viên hỗ trợ.
- Trạng thái dữ liệu: mới, đang xử lý, hoàn tất, hết hạn.
- Rủi ro: mất dữ liệu, sai quyền, trùng giao dịch, không nhất quán.
- Nền tảng: trình duyệt, thiết bị hoặc cấu hình.
- Tích hợp: API, queue, payment sandbox hoặc dịch vụ ngoài.

Mỗi charter cần có phạm vi riêng và liên kết với mục tiêu chất lượng chung.

### 8.2. Dùng session ID và liên kết truy vết

Đặt Session ID ổn định, ví dụ:

- EXP-CHECKOUT-012
- EXP-AUTH-006
- EXP-ORDER-CANCEL-004

Session ID nhận diện phiên, còn Charter ID nhận diện mục tiêu. Một charter có thể được thực hiện qua nhiều phiên; một phiên không nên gộp nhiều mục tiêu không liên quan mà không có ghi chú riêng.

Liên kết phiên với:

- Requirement hoặc user story.
- Risk ID.
- Test case hoặc test suite liên quan.
- Defect ID.
- Build và deployment.
- Các phiên trước và follow-up.

### 8.3. Chia sẻ kết quả giữa người kiểm thử

Khi chuyển giao phiên cho người khác, cung cấp:

- Charter và mục tiêu.
- Build, môi trường, cấu hình.
- Fixture hoặc dữ liệu cần thiết.
- Phát hiện đã xác nhận và câu hỏi còn mở.
- Các thao tác quan trọng đã thử.
- Các khu vực chưa được khám phá.
- Liên kết bằng chứng và defect.

Không chỉ gửi một video dài mà thiếu phần giải thích. Người nhận cần biết nên tiếp tục từ đâu và vì sao.

## 9. Ví dụ quản lý một phiên khám phá

Giả sử nhóm vừa triển khai thay đổi luồng hủy đơn hàng. Mục tiêu là tìm hiểu hệ thống xử lý ra sao khi người dùng hủy trong lúc thanh toán hoặc giao hàng đang chuyển trạng thái.

### 9.1. Charter

| Trường | Giá trị |
|---|---|
| Charter ID | EXP-ORDER-CANCEL-004 |
| Mục tiêu | Khám phá tính nhất quán khi hủy đơn ở các trạng thái chuyển tiếp |
| Build | build-1842 |
| Environment | staging |
| Dữ liệu | Các đơn test ở trạng thái PENDING, PAID và PROCESSING |
| Timebox | 60 phút |
| Rủi ro | Hủy thành công nhưng thanh toán hoặc giao hàng vẫn tiếp tục |
| Ngoài phạm vi | Kiểm thử tải và tích hợp nhà vận chuyển thật |

### 9.2. Hướng khám phá

Người kiểm thử có thể bắt đầu từ đơn PENDING, thử hủy rồi làm mới trang. Sau đó chọn đơn PAID và thử hủy khi callback thanh toán đang được xử lý. Với đơn PROCESSING, thử thao tác hủy ở UI và kiểm tra phản hồi API.

Mỗi lần thử ghi:

- ID đơn hàng và trạng thái trước thao tác.
- Thời điểm và hành động hủy.
- Trạng thái UI sau thao tác.
- Trạng thái API và dữ liệu backend.
- Trạng thái payment hoặc shipment sandbox.
- Correlation ID để truy vết sự kiện.

Nếu thấy UI báo đã hủy nhưng backend vẫn giữ PROCESSING, ghi observation và thu thập bằng chứng. Tiếp tục thử lại với một đơn khác để xác định lỗi có phụ thuộc trạng thái hay không.

### 9.3. Ghi chú và phát hiện

~~~text
Session ID: EXP-ORDER-CANCEL-004-S1
Charter ID: EXP-ORDER-CANCEL-004
Build: build-1842
Environment: staging

10:05 - Preflight PASS; dữ liệu gồm order-pending-04 và order-paid-09.
10:12 - Hủy order-pending-04.
       Observation: UI báo đã hủy; API trả trạng thái CANCELLED.
10:20 - Hủy order-paid-09 khi callback sandbox đang chờ.
       Observation: UI báo CANCELLED; trạng thái shipment vẫn PROCESSING.
       Evidence: order ID, correlation ID corr-882, log đã lọc.
10:31 - Refresh trang và truy vấn lại trạng thái.
       Observation: UI vẫn CANCELLED; shipment vẫn PROCESSING.
       Interpretation: có thể thiếu đồng bộ trạng thái shipment sau hủy.
10:42 - Tái hiện với một đơn PAID khác; chưa tái hiện được.
       Finding: cần kiểm tra timing của callback và trạng thái shipment.
10:55 - Debrief: tạo investigation item; cần phiên tiếp theo với callback delay.
~~~

### 9.4. Kết luận phiên

Phiên đã khám phá được trạng thái PENDING và một tình huống chuyển tiếp PAID. Phát hiện về shipment chưa đủ điều kiện kết luận defect ổn định vì chỉ tái hiện một lần. Nhóm giữ bằng chứng, mở investigation item và tạo charter tiếp theo tập trung vào callback đến muộn.

Cách ghi này giúp nhóm không đánh đồng một quan sát đơn lẻ với nguyên nhân đã xác định, đồng thời vẫn giữ được tín hiệu rủi ro cần theo dõi.

## 10. Chỉ số và đánh giá chất lượng phiên

Chỉ số giúp đánh giá mức độ hữu ích của hoạt động khám phá, nhưng không nên biến chúng thành mục tiêu số lượng defect hoặc thao tác.

| Chỉ số | Ý nghĩa | Cách diễn giải |
|---|---|---|
| Charter completion | Mức độ xử lý mục tiêu phiên | Đọc cùng phạm vi, phát hiện và câu hỏi còn mở |
| Session coverage | Các luồng, trạng thái hoặc rủi ro đã được khám phá | Không đồng nghĩa với tỷ lệ bao phủ test case |
| Defect confirmed | Số phát hiện đã được xác nhận là lỗi | Xem cùng mức độ nghiêm trọng và độ mới |
| Investigation items | Số câu hỏi hoặc giả thuyết cần xác minh thêm | Có thể là đầu ra hữu ích dù chưa tạo defect |
| Evidence completeness | Mức đầy đủ của ghi chú và bằng chứng | Đánh giá khả năng tái hiện và truy vết |
| Blocked time | Thời gian mất do môi trường hoặc phụ thuộc | Dùng để cải thiện chuẩn bị, không đánh đồng với khám phá |
| Session overlap | Mức trùng lặp phạm vi giữa các phiên | Điều chỉnh charter và phân công |
| Follow-up closure | Tỷ lệ câu hỏi hoặc phát hiện được xử lý tiếp | Theo dõi việc chuyển giao và học hỏi |

Không nên dùng số defect trên mỗi giờ làm thước đo năng suất chính. Người kiểm thử có thể tìm được ít defect nhưng phát hiện một rủi ro nghiêm trọng hoặc làm rõ một giả định quan trọng. Cần xem xét chất lượng ghi chú, độ sâu khám phá và giá trị thông tin thu được.

## 11. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Charter quá rộng | Người kiểm thử không biết ưu tiên gì | Chia theo luồng, trạng thái hoặc rủi ro |
| Charter quá chi tiết | Phiên trở thành scripted test cứng nhắc | Giữ mục tiêu và giới hạn, cho phép điều chỉnh phép thử |
| Không ghi chú trong lúc chạy | Quên dữ liệu, trình tự và điều kiện tái hiện | Ghi action và observation ngay sau phát hiện |
| Trộn observation với giả thuyết | Báo cáo kết luận quá sớm | Tách sự kiện, diễn giải và câu hỏi |
| Không ghi build hoặc môi trường | Kết quả không thể so sánh hoặc tái hiện | Ghi context trong session header |
| Không có timebox | Phiên kéo dài và khó quản lý nguồn lực | Đặt thời lượng, điểm dừng và debrief |
| Đổi phạm vi mà không ghi lý do | Khó đánh giá charter đã hoàn thành tới đâu | Ghi scope change và follow-up |
| Tạo defect từ mọi dấu hiệu | Tăng defect trùng hoặc không đủ bằng chứng | Triage trước, phân biệt finding và defect |
| Chỉ lưu video hoặc ảnh | Thiếu dữ liệu và bước tái hiện | Liên kết ghi chú, ID đối tượng và log |
| Không tổng kết phiên | Phát hiện không được chuyển thành hành động | Debrief và tạo follow-up rõ ràng |
| Đếm defect làm KPI chính | Khuyến khích tìm lỗi số lượng thay vì học về rủi ro | Đánh giá giá trị phát hiện và chất lượng bằng chứng |

## 12. Checklist quản lý phiên kiểm thử khám phá

### Trước phiên

- [ ] Có Session ID và Charter ID.
- [ ] Mục tiêu, phạm vi, ngoài phạm vi và rủi ro đã rõ.
- [ ] Timebox và người tham gia được xác định.
- [ ] Build, môi trường và cấu hình được ghi nhận.
- [ ] Tài khoản, quyền và dữ liệu kiểm thử đã sẵn sàng.
- [ ] Tích hợp có tác động bên ngoài dùng sandbox hoặc mock phù hợp.
- [ ] Kênh log, trace và lưu bằng chứng có thể truy cập.

### Trong phiên

- [ ] Mỗi phép thử quan trọng có action và observation.
- [ ] Dữ liệu và trạng thái ban đầu được ghi nhận.
- [ ] Sự kiện, giả thuyết và câu hỏi được tách riêng.
- [ ] Bằng chứng liên kết với Session ID và mã đối tượng.
- [ ] Thay đổi hướng khám phá có lý do.
- [ ] Phát hiện rủi ro cao được dừng và chuyển đúng owner.
- [ ] Không để dữ liệu nhạy cảm xuất hiện trong ghi chú hoặc artifact.

### Sau phiên

- [ ] Trạng thái charter được đánh giá.
- [ ] Findings, defects và investigation items được phân loại.
- [ ] Bằng chứng đủ để tái hiện hoặc điều tra.
- [ ] Rủi ro và câu hỏi còn mở được ghi lại.
- [ ] Các phiên hoặc test case follow-up được liên kết.
- [ ] Dữ liệu và tài nguyên tạm được dọn dẹp theo quy trình.
- [ ] Debrief và báo cáo đã được lưu.

## 13. Nguyên tắc vận hành cần ghi nhớ

- Mỗi phiên khám phá cần có mục tiêu, phạm vi, timebox và mã nhận diện.
- Charter định hướng câu hỏi và rủi ro, không cần cố định mọi thao tác.
- Chuẩn bị đúng build, môi trường, quyền và dữ liệu trước khi bắt đầu.
- Ghi action, observation, interpretation và question riêng biệt.
- Dùng heuristic để mở rộng khám phá theo rủi ro.
- Thu thập bằng chứng có ngữ cảnh và bảo vệ dữ liệu nhạy cảm.
- Phân biệt finding, investigation item và defect đã xác nhận.
- Tái hiện bằng cách thu hẹp điều kiện và thay đổi từng yếu tố.
- Debrief để đánh giá charter, rủi ro còn lại và phiên tiếp theo.
- Liên kết session với requirement, risk, build, defect và test suite.
- Đánh giá giá trị phiên bằng chất lượng thông tin, không chỉ số defect.

Quản lý phiên kiểm thử khám phá giúp nhóm giữ được sự linh hoạt trong cách tìm hiểu sản phẩm mà vẫn có mục tiêu, ghi chú và bằng chứng rõ ràng. Khi mỗi phiên có thể được tiếp nối và truy vết, những phát hiện từ khám phá sẽ trở thành đầu vào hữu ích cho quản lý defect, cải thiện test case, kiểm thử hồi quy và quyết định chất lượng trong toàn bộ chu trình phát triển.
