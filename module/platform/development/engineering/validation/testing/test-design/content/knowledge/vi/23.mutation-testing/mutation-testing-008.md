# Ưu tiên mutation theo rủi ro và chi phí thực thi

## Mục tiêu

Mutation testing đánh giá khả năng phát hiện lỗi của bộ kiểm thử bằng cách tạo các biến thể nhỏ có chủ đích trong chương trình, gọi là *mutant*, rồi xem test suite có phát hiện sự thay đổi đó hay không. Một mutant bị test phát hiện thường được gọi là *killed*; mutant vẫn cho test pass được gọi là *survived*. Kết quả giúp tìm những vùng code mà test chưa đủ nhạy, nhưng số lượng mutant có thể rất lớn và chi phí chạy mutation testing thường cao hơn nhiều so với chạy test thông thường.

Vì vậy, không phải mutant nào cũng cần được chạy trước, chạy với toàn bộ test suite hoặc chạy ở mọi pull request. Người thiết kế cần ưu tiên những mutation có khả năng đại diện cho lỗi gây hậu quả cao, nằm trong code quan trọng hoặc mới thay đổi, đồng thời cân đối chi phí tạo mutant, biên dịch, chạy test và phân tích kết quả. Ưu tiên theo rủi ro giúp tập trung vào điều có thể làm hỏng sản phẩm; ưu tiên theo chi phí giúp sử dụng ngân sách kiểm thử hiệu quả.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, bài học này trình bày cách xác định rủi ro của code và yêu cầu, lựa chọn mutation operator, chọn test phù hợp cho từng mutant, ước lượng chi phí, lập lịch theo ngân sách, xử lý mutant tương đương và kết quả chưa rõ, cùng ví dụ thực tế và cách báo cáo. Mục tiêu không phải chạy được nhiều mutant nhất, mà là tạo bằng chứng đáng tin về khả năng phát hiện lỗi ở những hành vi quan trọng.

## 1. Vì sao cần ưu tiên mutation?

Một dự án có thể tạo hàng nghìn hoặc hàng chục nghìn mutant. Nếu mỗi mutant yêu cầu biên dịch lại và chạy hàng trăm test, thời gian thực thi có thể tăng từ vài phút lên nhiều giờ hoặc nhiều ngày. Chạy toàn bộ mutation suite sau mỗi thay đổi nhỏ có thể làm chậm phản hồi cho lập trình viên và tiêu tốn tài nguyên CI.

Mặt khác, chỉ chọn mutant rẻ nhất cũng không bảo đảm kiểm tra đúng rủi ro. Một mutant trong hàm định dạng nhãn giao diện có thể chạy rất nhanh nhưng ít ảnh hưởng; một mutant trong logic tính tiền hoặc phân quyền có thể tốn nhiều thời gian hơn nhưng đại diện cho hậu quả nghiêm trọng.

Ưu tiên mutation cần trả lời hai câu hỏi:

1. **Giá trị kiểm thử:** Nếu thay đổi này tồn tại trong code thật, hậu quả và khả năng xảy ra lỗi có đáng quan tâm không? Mutant có liên quan đến yêu cầu hoặc vùng code quan trọng không?
2. **Chi phí kiểm tra:** Cần bao nhiêu thời gian và tài nguyên để tạo, biên dịch, chạy và phân tích mutant? Có thể dùng một tập test nhỏ hơn để phát hiện nó không?

### 1.1. Mutation score không phải thứ tự ưu tiên

Mutation score đo tỷ lệ mutant hợp lệ, không tương đương đã được test phát hiện. Nó là một chỉ số tổng hợp sau khi chạy. Nó không tự nói mutant nào nguy hiểm hơn, test nào cần chạy trước hoặc chi phí nào là hợp lý.

Hai module có cùng mutation score vẫn có thể có mức bảo đảm rất khác nhau. Module A có thể sống sót ở các mutant trong mã hiển thị ít quan trọng; module B có thể sống sót ở mutant cho phép người dùng không có quyền thực hiện giao dịch. Nếu chỉ nhìn phần trăm, khác biệt rủi ro bị che khuất.

### 1.2. Ưu tiên là quyết định theo ngữ cảnh

Thứ tự chạy có thể thay đổi theo mục tiêu:

- Trong pull request, ưu tiên mutant ở dòng vừa sửa và các hành vi liên quan trực tiếp.
- Trước phát hành, mở rộng sang logic nghiệp vụ trọng yếu và vùng có lịch sử lỗi.
- Theo lịch, chạy tập rộng hơn để đánh giá chất lượng test suite.
- Khi điều tra một sự cố, ưu tiên mutation liên quan đến nguyên nhân và các đường xử lý tương tự.

Không dùng một thứ tự cố định cho mọi loại thay đổi và mọi môi trường.

## 2. Ôn lại đơn vị đánh giá trong mutation testing

Mutation testing tạo một thay đổi nhỏ trong chương trình để mô phỏng một dạng lỗi có thể xảy ra. Ví dụ, thay `>` bằng `>=`, đổi `&&` thành `||`, bỏ một lời gọi hàm hoặc thay một giá trị trả về.

### 2.1. Mutant và mutation operator

- **Mutation operator:** quy tắc tạo biến thể, chẳng hạn đổi toán tử so sánh, toán tử số học, điều kiện logic hoặc giá trị hằng.
- **Mutant:** phiên bản chương trình sau khi áp dụng một operator tại một vị trí cụ thể.
- **Mutation point:** vị trí code bị thay đổi.
- **Test execution:** chạy một hoặc nhiều test với mutant.
- **Kill:** test phát hiện khác biệt có ý nghĩa theo tiêu chí của mutation framework.
- **Survive:** test suite hoàn tất nhưng không phát hiện khác biệt.

Một operator có thể tạo nhiều mutant ở nhiều vị trí. Một mutant cụ thể có thể chỉ được một số test liên quan phát hiện.

### 2.2. Kết quả cần phân loại

Không nên gộp mọi mutant không có kết quả thành survived.

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| Killed | Có test phát hiện khác biệt được định nghĩa | Ghi test đã kill và bằng chứng |
| Survived | Test chạy xong nhưng không phát hiện khác biệt | Xem xét thiếu test hoặc assertion yếu |
| Equivalent | Thay đổi không làm đổi hành vi quan sát được trong miền liên quan | Xác minh và loại khỏi mẫu số theo quy ước |
| No coverage | Test không thực thi mutation point | Bổ sung test đi tới code hoặc đánh giá phạm vi |
| Compile error / invalid mutant | Mutant không tạo được chương trình có thể chạy | Phân loại riêng; không coi là test kill |
| Timeout / infrastructure error | Không xác định được kết quả vì giới hạn hoặc môi trường | Tái chạy và phân tích nguyên nhân |
| Stillborn | Mutant bị loại ngay ở giai đoạn tạo hoặc biên dịch theo đặc tính công cụ | Báo riêng theo định nghĩa framework |

`No coverage` thường là một dạng giải thích vì sao mutant survived, chứ không tự động là một loại mutant tương đương. Nếu code không được thực thi, bộ test chưa cung cấp bằng chứng về hành vi tại mutation point.

### 2.3. Mutation score

Một cách tính thường dùng là:

`Mutation score = Killed / (Generated valid mutants - Confirmed equivalent mutants) × 100%`

Quy ước cụ thể phụ thuộc công cụ và chính sách dự án. Mutant lỗi biên dịch, mutant không hợp lệ và các lần chạy lỗi hạ tầng cần được báo riêng, không tự ý tính như killed. Nếu công cụ có định nghĩa mẫu số khác, báo cáo phải ghi rõ.

Mutation score cao không chứng minh mọi yêu cầu đều được kiểm tra. Một suite có thể kill nhiều mutant dễ nhưng vẫn bỏ sót một mutant quan trọng hoặc không có assertion đủ mạnh cho tác động nghiệp vụ.

## 3. Xác định rủi ro trước khi chọn mutant

Ưu tiên mutation bắt đầu từ chức năng và hậu quả, không bắt đầu từ danh sách mutant do công cụ sinh ra. Cần hiểu code đang phục vụ quy tắc nào, ai chịu tác động và điều gì có thể sai.

### 3.1. Tác động nếu hành vi bị sai

Đánh giá hậu quả theo các nhóm:

- **Tài chính:** tính sai giá, thu tiền trùng, hoàn tiền sai, bỏ qua phí hoặc giới hạn.
- **Bảo mật và quyền:** cho phép truy cập trái phép, bỏ qua kiểm tra vai trò hoặc lộ dữ liệu.
- **Tính toàn vẹn dữ liệu:** ghi sai, mất, nhân đôi hoặc làm hỏng quan hệ dữ liệu.
- **Vận hành:** làm gián đoạn quy trình, tạo hàng đợi lỗi hoặc ngăn phục hồi.
- **Trải nghiệm:** người dùng không hoàn thành tác vụ hoặc nhận trạng thái sai.
- **Tuân thủ:** vi phạm chính sách, hợp đồng hoặc nghĩa vụ lưu trữ.

Hậu quả nghiêm trọng thường được ưu tiên cao hơn, kể cả khi xác suất xảy ra thấp.

### 3.2. Khả năng xảy ra và mức phơi nhiễm

Xem xét:

- Đường code được gọi thường xuyên đến mức nào.
- Có bao nhiêu người dùng, giao dịch hoặc hệ thống phụ thuộc.
- Điều kiện kích hoạt có phổ biến không.
- Logic có nhiều nhánh, điều kiện biên hoặc phép chuyển đổi phức tạp không.
- Có lịch sử defect tại vùng này không.
- Vừa thay đổi lớn, refactor hoặc thêm dependency không.
- Dữ liệu đến từ bên ngoài hoặc có thể bị kiểm soát bởi người dùng không.

Đường code ít được gọi nhưng liên quan đến quyền quản trị, xóa dữ liệu hoặc khôi phục vẫn có thể có rủi ro cao.

### 3.3. Khả năng phát hiện và phục hồi

Một lỗi có thể gây hậu quả lớn hơn nếu khó phát hiện hoặc không thể phục hồi tự động. Xem xét log, audit trail, đối soát, idempotency, rollback, cảnh báo và khả năng khôi phục dữ liệu.

Không nên hạ ưu tiên một vùng chỉ vì có log. Log giúp điều tra nhưng không ngăn hành vi sai xảy ra.

### 3.4. Liên kết code với yêu cầu và rủi ro

Với mỗi vùng code quan trọng, xác định:

- Requirement ID hoặc business rule ID.
- Component, method hoặc mutation point.
- Tác nhân và dữ liệu ảnh hưởng.
- Hậu quả nếu operator làm đổi hành vi.
- Test scenario hiện có.
- Bằng chứng và khoảng trống cần kiểm tra.

Nếu chưa biết mutation point phục vụ rule nào, đó là khoảng trống truy vết cần điều tra trước khi đánh giá ưu tiên.

## 4. Xếp hạng rủi ro của mutation point

Có thể dùng thang định tính như Critical, High, Medium và Low. Nếu dự án dùng thang số, cần định nghĩa tiêu chí rõ và tránh coi điểm số là xác suất chính xác.

### 4.1. Ma trận tác động và khả năng xảy ra

| Tác động | Khả năng cao | Khả năng vừa | Khả năng thấp |
|---|---|---|---|
| Rất cao | Critical | Critical / High | High |
| Cao | High | High | Medium / High |
| Trung bình | Medium / High | Medium | Low / Medium |
| Thấp | Medium | Low | Low |

Ma trận chỉ là ví dụ. Tổ chức cần định nghĩa ngưỡng và quy tắc nâng ưu tiên, chẳng hạn quyền truy cập hoặc giao dịch tài chính có thể được xếp mức cao bất kể tần suất.

### 4.2. Các tín hiệu nâng ưu tiên

- Mutation point nằm trong authorization, authentication hoặc kiểm tra tenant.
- Mutation point quyết định số tiền, số lượng, quota hoặc giới hạn.
- Mutation point quyết định chuyển trạng thái không thể đảo ngược.
- Code vừa thay đổi hoặc vừa được refactor.
- Có defect lặp lại hoặc incident liên quan.
- Nhiều component phụ thuộc vào kết quả.
- Khó phát hiện hoặc phục hồi khi sai.

### 4.3. Các tín hiệu giảm ưu tiên tương đối

- Code thuần trình bày, không ảnh hưởng dữ liệu hoặc quyết định nghiệp vụ.
- Mutation point được bao phủ bởi một invariant mạnh ở tầng cao hơn.
- Tác động nhỏ, phạm vi hạn chế và dễ phục hồi.
- Mutation không đại diện cho một lỗi thực tế trong ngữ cảnh code.

Giảm ưu tiên không có nghĩa bỏ qua vĩnh viễn. Ghi lại lý do và điều kiện cần xem xét lại, đặc biệt khi chức năng thay đổi.

### 4.4. Không đánh giá rủi ro chỉ từ loại operator

Đổi `>` thành `>=` có thể rất quan trọng ở ngưỡng thanh toán, nhưng ít quan trọng ở phép so sánh dùng để chọn màu trang trí. Đổi `&&` thành `||` có thể mở quyền trái phép hoặc chỉ làm thay đổi bộ lọc không quan trọng. Vị trí và ngữ nghĩa quyết định rủi ro, không phải tên operator đơn lẻ.

## 5. Phân loại mutation operator theo giá trị phát hiện lỗi

Mutation operator mô phỏng các kiểu sai phổ biến. Một số operator thường có giá trị cao hơn trong một miền nghiệp vụ cụ thể.

### 5.1. Toán tử điều kiện và so sánh

- `>` ↔ `>=`, `<` ↔ `<=`.
- `==` ↔ `!=`.
- Đổi điều kiện biên hoặc bỏ một điều kiện.
- Thay `AND` bằng `OR` hoặc ngược lại.
- Đảo điều kiện boolean.

Các operator này thường quan trọng ở kiểm tra quyền, ngưỡng giá, số lượng, thời hạn, quota và chuyển trạng thái.

### 5.2. Toán tử số học

- `+` ↔ `-`.
- `*` ↔ `/` khi hợp lệ về kiểu và miền.
- Tăng hoặc giảm hằng số.
- Đổi thứ tự làm tròn hoặc bỏ bước làm tròn.
- Thay phép chia nguyên bằng chia thực hoặc ngược lại.

Ưu tiên các phép tính ảnh hưởng đến tiền, thuế, phí, số dư, phân bổ và giới hạn. Không phải mọi mutation số học đều có ý nghĩa nếu kết quả không thể quan sát hoặc miền dữ liệu không đi tới khác biệt.

### 5.3. Mutation giá trị trả về và hằng số

- Thay `true` thành `false`.
- Thay `0` bằng `1` hoặc một hằng số khác.
- Thay enum bằng trạng thái kế cận.
- Thay chuỗi mã lỗi hoặc giá trị mặc định.
- Trả về `null` thay vì object hoặc collection.

Các thay đổi này đáng ưu tiên ở logic fallback, lỗi, mặc định, quyền và trạng thái.

### 5.4. Mutation lời gọi và side effect

- Bỏ lời gọi cập nhật hoặc lưu dữ liệu.
- Bỏ phát event hoặc audit log.
- Bỏ kiểm tra quyền.
- Thay thứ tự lời gọi.
- Bỏ bước kiểm tra hoặc xử lý exception.

Những operator này có thể tạo ra lỗi có tác động lớn nhưng cũng có thể khó phân tích nếu mutant làm chương trình không còn chạy được. Cần xem xét theo hợp đồng và cách quan sát side effect.

### 5.5. Domain-specific mutation

Operator theo miền có thể mô phỏng lỗi thực tế tốt hơn operator tổng quát:

- Bỏ điều kiện miễn phí giao hàng.
- Áp dụng mã giảm giá khi mã đã hết hạn.
- Không kiểm tra chủ sở hữu đơn hàng.
- Cho phép chuyển trạng thái bỏ qua bước phê duyệt.
- Không khấu trừ tồn kho khi xác nhận đơn.
- Dùng timezone mặc định thay vì timezone nghiệp vụ.
- Chỉ hoàn tiền một phần nhưng đánh dấu đã hoàn tất toàn bộ.

Các operator này thường cần được thiết kế từ business rule và defect history. Không nên tạo mutant nghiệp vụ tùy tiện mà không có expected behavior rõ ràng.

## 6. Ước lượng chi phí thực thi mutation

Chi phí không chỉ là thời gian chạy một test. Một mutant có thể cần tạo, biên dịch, khởi tạo môi trường, chạy một tập test, thu coverage, lưu log và phân tích kết quả.

### 6.1. Thành phần chi phí

| Thành phần | Câu hỏi cần đánh giá |
|---|---|
| Sinh mutant | Có bao nhiêu mutation point và operator? |
| Build/compile | Có phải biên dịch lại toàn module hoặc toàn repository? |
| Test startup | Mỗi lần chạy có cần khởi động dịch vụ, container hoặc database? |
| Test execution | Bộ test liên quan chạy mất bao lâu? |
| Setup/reset | Có phải tạo fixture, dữ liệu hoặc trạng thái mới? |
| External dependency | Có cần sandbox, simulator hoặc dịch vụ phụ thuộc? |
| Flakiness/retry | Test có cần chạy lại để xác nhận? |
| Triage | Mutant có dễ phân biệt equivalent, invalid và survived không? |
| Tài nguyên | Có cần worker, license hoặc môi trường riêng? |

### 6.2. Ước lượng theo lịch sử

Nếu đã có dữ liệu từ các lần chạy trước, dùng median hoặc percentile của thời gian thực tế thay vì lấy một lần chạy tốt nhất. Tách thời gian compile, startup và test execution để biết nút thắt nằm ở đâu.

Nếu chưa có dữ liệu, chạy pilot trên một tập mutant đại diện: một số operator, một số module, test nhanh và test tích hợp. Ghi thời gian và tỷ lệ kết quả cần phân tích thủ công.

### 6.3. Chi phí cố định và chi phí biên

Một lần khởi động môi trường có thể tốn nhiều thời gian hơn chạy thêm một test. Khi đó, nhóm test nhiều mutant trong cùng một phiên hoặc dùng worker có thể tiết kiệm chi phí. Ngược lại, nếu mỗi mutant cần trạng thái database riêng, chi phí reset có thể chiếm phần lớn.

Hiểu cấu trúc chi phí giúp chọn cách batch, parallelize và test selection phù hợp.

### 6.4. Không hy sinh độ tin cậy để giảm thời gian

Không hạ timeout đến mức test hợp lệ thường xuyên bị kill, không bỏ assertion quan trọng hoặc dùng môi trường không tái lập chỉ để tăng số mutant chạy. Kết quả nhanh nhưng sai lệch sẽ tạo cảm giác bảo đảm giả.

## 7. Ước lượng giá trị kiểm thử của một mutant

Rủi ro của mutation point cho biết hậu quả tiềm tàng. Giá trị của một mutant còn phụ thuộc khả năng đại diện cho lỗi, khả năng quan sát khác biệt và mức thông tin nó đem lại.

### 7.1. Mức liên quan đến yêu cầu

Ưu tiên mutant có thể làm thay đổi:

- Acceptance criteria.
- Business rule trọng yếu.
- Quyền hoặc ranh giới dữ liệu.
- Trạng thái cuối và side effect.
- Tính toán hoặc giới hạn.
- Hợp đồng tích hợp.

Mutant trong code không có liên kết yêu cầu cần được điều tra, nhưng không nhất thiết đứng trước một mutant liên quan đến rule có hậu quả cao.

### 7.2. Khả năng được test phát hiện

Một mutant có thể nằm trong code rủi ro cao nhưng hiện không có test nào đi tới mutation point. Đây vẫn là ưu tiên cao để bổ sung test reachability. Một mutant khác có nhiều test bao phủ nhưng assertion yếu; chạy test liên quan có thể nhanh chóng cho biết suite có phát hiện thay đổi không.

Xem xét:

- Có test đi tới mutation point không?
- Test nào kiểm tra kết quả của điều kiện hoặc lời gọi bị thay đổi?
- Assertion có quan sát được hậu quả không?
- Có side effect cần xác minh không?
- Mutant có thể bị che bởi dữ liệu hoặc fixture không?

### 7.3. Giá trị thông tin

Một mutant sống sót ở logic quan trọng có thể cho biết một lỗ hổng test cụ thể. Một mutant tương đương đã được xác minh có thể cho biết operator không phù hợp với ngữ cảnh. Một nhóm mutant cùng sống sót có thể chỉ ra thiếu assertion hoặc thiếu dữ liệu biên.

Ưu tiên phân tích những kết quả có khả năng thay đổi quyết định về test design.

## 8. Xếp thứ tự theo rủi ro và chi phí

Một cách tiếp cận thực dụng là đánh giá riêng mức rủi ro và chi phí, sau đó xếp nhóm ưu tiên. Không cần giả vờ rằng điểm số là phép đo chính xác tuyệt đối.

### 8.1. Ma trận rủi ro và chi phí

| Rủi ro | Chi phí thấp | Chi phí vừa | Chi phí cao |
|---|---|---|---|
| Critical | Chạy ngay | Chạy sớm, tối ưu test selection | Lập lịch riêng, có thể chia giai đoạn |
| High | Chạy sớm | Chạy trong pipeline chính hoặc nightly | Chọn mutant/test đại diện và ghi phần còn lại |
| Medium | Chạy khi có ngân sách | Chạy theo lịch | Lấy mẫu hoặc chỉ chạy khi code thay đổi |
| Low | Chạy khi thuận tiện | Lấy mẫu định kỳ | Có thể hoãn, ghi lý do |

### 8.2. Heuristic giá trị trên chi phí

Có thể dùng một điểm ưu tiên nội bộ:

`Priority ≈ (Risk weight × Expected information gain) / Estimated execution cost`

Trong đó:

- `Risk weight` phản ánh tác động, khả năng và mức phơi nhiễm.
- `Expected information gain` ước lượng khả năng mutant cho biết test suite đang thiếu gì hoặc xác nhận một vùng quan trọng.
- `Estimated execution cost` gồm build, test, setup và triage.

Đây là heuristic để sắp thứ tự, không phải chuẩn thống kê. Không so sánh điểm giữa các nhóm nếu thang đo chưa được chuẩn hóa. Khi thiếu dữ liệu để ước lượng information gain, dùng nhãn định tính như High/Medium/Low và ghi căn cứ.

### 8.3. Không để chi phí lấn át rủi ro

Nếu một mutation có thể cho phép truy cập trái phép hoặc làm sai số dư, chi phí cao không phải lý do duy nhất để bỏ qua. Có thể chia nhỏ tập test, chạy trong nightly hoặc dùng môi trường riêng. Mục tiêu là tìm cách kiểm tra với ngân sách hợp lý và báo cáo phần chưa được chạy.

### 8.4. Ví dụ xếp hạng

| Mutant | Rủi ro | Chi phí ước lượng | Thứ tự tham khảo | Lý do |
|---|---|---|---|---|
| Bỏ kiểm tra chủ sở hữu đơn | Critical | Vừa | 1 | Có thể lộ dữ liệu và cho phép thao tác trái phép |
| Đổi `>=` thành `>` ở ngưỡng miễn phí giao hàng | High | Thấp | 2 | Lỗi biên ảnh hưởng tổng tiền, chạy test nhanh |
| Bỏ event audit sau phê duyệt | High | Cao | 3 | Ảnh hưởng truy vết; cần tích hợp dependency |
| Đổi nhãn phụ trên màn hình | Low | Thấp | 4 | Tác động hạn chế, dễ kiểm tra |
| Đổi màu placeholder | Low | Vừa | 5 | Giá trị thấp so với chi phí setup UI |

Thứ tự là ví dụ. Nếu audit event là yêu cầu tuân thủ trọng yếu, mutant audit có thể được nâng lên trước. Rủi ro và yêu cầu cụ thể luôn quyết định thứ tự.

## 9. Chọn test case cho từng mutant

Không phải mutant nào cũng cần chạy toàn bộ test suite. Nếu có mapping giữa test và mutation point, có thể chọn tập test liên quan trước.

### 9.1. Test reachability và test detection

Phân biệt:

- **Reachability:** test có thực thi tới vị trí mutant không?
- **Infection:** thay đổi có làm trạng thái nội bộ khác đi không?
- **Propagation:** khác biệt nội bộ có truyền tới output hoặc trạng thái quan sát được không?
- **Detection:** assertion có phát hiện khác biệt đó không?

Một test có thể đi qua mutation point nhưng không làm điều kiện khác biệt xuất hiện. Hoặc khác biệt nội bộ xảy ra nhưng không được truyền ra output. Assertion yếu có thể khiến mutant survived.

### 9.2. Lập kill matrix

Kill matrix biểu diễn test nào kill mutant nào. Ví dụ:

| Test | M-01: bỏ owner check | M-02: đổi ngưỡng | M-03: bỏ audit event |
|---|---:|---:|---:|
| T-01: chủ sở hữu truy cập đơn |  |  |  |
| T-02: người khác truy cập đơn | X |  |  |
| T-03: giá trị đúng ngưỡng |  | X |  |
| T-04: giá trị ngay dưới ngưỡng |  | X |  |
| T-05: phê duyệt và kiểm tra audit |  |  | X |

Matrix cần dựa trên kết quả thực thi thật. Không đánh dấu X chỉ vì test có vẻ liên quan.

### 9.3. Chạy test nhỏ trước

Với mỗi mutant:

1. Xác định test có reach mutation point.
2. Ưu tiên test có dữ liệu làm thay đổi nhánh liên quan.
3. Chạy assertion kiểm tra output và side effect.
4. Dừng sớm khi mutant đã bị kill nếu mục tiêu chỉ là phân loại mutant.
5. Chạy test rộng hơn khi cần bằng chứng regression, phát hiện tương tác hoặc phân tích flaky.

Dừng sau kill giúp tiết kiệm chi phí mutation analysis, nhưng không có nghĩa đã chạy toàn bộ test suite cho mutant đó. Báo cáo nên ghi test nào đã được chạy và tiêu chí dừng.

### 9.4. Test prioritization không thay thế test completeness

Test liên quan có thể chạy trước để có kết quả nhanh. Với mutant sống sót, cần xác minh test suite còn lại có thể phát hiện không trước khi kết luận lỗ hổng. Không được coi “không bị kill trong tập test nhanh” là “không thể bị kill”.

## 10. Ưu tiên theo thay đổi code (change-based mutation)

Khi code thay đổi, vùng mới sửa thường có xác suất lỗi cao hơn và phản hồi nhanh có giá trị lớn. Có thể chạy mutation testing tập trung vào diff và vùng phụ thuộc.

### 10.1. Phạm vi trực tiếp

Chọn mutation point trong:

- Dòng vừa thêm hoặc sửa.
- Hàm chứa thay đổi.
- Điều kiện và biểu thức được refactor.
- Các nhánh xử lý lỗi mới.
- Logic tạo side effect được sửa.

### 10.2. Phạm vi phụ thuộc

Một thay đổi có thể ảnh hưởng caller, callee, mapper, validator, serializer hoặc component tiêu thụ kết quả. Chỉ mutation trong diff có thể bỏ sót tác động ở vùng liên quan.

Dùng call graph, dependency graph, module ownership hoặc trace test để xác định phạm vi hợp lý. Ghi rõ cách chọn vùng phụ thuộc.

### 10.3. Giới hạn của diff-based selection

- Lỗi có thể phát sinh ở code không đổi nhưng bị thay đổi đầu vào tác động.
- Refactor có thể làm thay đổi ngữ nghĩa ở nhiều vị trí.
- Mutation point trong generated code hoặc dependency có thể không nằm trong diff.
- Một test tích hợp có thể phát hiện lỗi ở nhiều module.

Vì vậy, diff-based mutation phù hợp cho phản hồi nhanh, còn chiến dịch rộng hơn vẫn cần chạy theo lịch hoặc trước mốc phát hành.

## 11. Ưu tiên theo test suite và mutation point

Một mutant chỉ cần một test đủ mạnh để kill, nhưng việc tìm test đó có thể tốn thời gian. Có thể dùng metadata và kết quả lịch sử để chọn test.

### 11.1. Sử dụng coverage map

Coverage map cho biết test nào đi qua file, method, branch hoặc mutation point. Dùng map để loại test chắc chắn không tới được vị trí, nhưng cần lưu ý coverage theo dòng không chứng minh test sẽ kích hoạt khác biệt.

### 11.2. Sử dụng lịch sử kill

Nếu một test thường kill các mutant của một operator hoặc vùng code, có thể ưu tiên test đó. Tuy nhiên, không suy rộng quá mức: test từng kill một mutant `>` ở module A không bảo đảm kill mutant tương tự ở module B.

### 11.3. Set cover và tập test tối thiểu

Có thể xem việc chọn test như một bài toán chọn tập: chọn ít test nhất nhưng bao phủ các mutant mục tiêu hoặc đạt ngân sách phát hiện mong muốn. Đây là một dạng set cover, thường khó tối ưu tuyệt đối khi dữ liệu lớn.

Một heuristic đơn giản là chọn test kill được nhiều mutant rủi ro cao chưa được kill, sau đó cập nhật tập còn lại. Tuy nhiên, cần tránh chỉ tối ưu số lượng mutant mà bỏ qua mức rủi ro.

### 11.4. Tập test đại diện

Với từng vùng code quan trọng, duy trì một nhóm test đại diện đã được chứng minh có thể kill các mutation operator liên quan. Nhóm này giúp chạy nhanh trong CI; full suite tiếp tục chạy định kỳ.

## 12. Giảm chi phí mà vẫn giữ giá trị

Có nhiều cách giảm chi phí. Nên đo tác động của từng cách để bảo đảm việc tối ưu không làm mất khả năng phát hiện lỗi quan trọng.

### 12.1. Chọn operator theo rủi ro

Không phải mọi operator đều có giá trị ngang nhau trong mọi module. Với logic tính tiền, ưu tiên toán tử số học, so sánh, làm tròn và điều kiện áp dụng. Với phân quyền, ưu tiên đảo điều kiện, bỏ guard, thay kết quả kiểm tra vai trò. Với parser, ưu tiên thay đổi độ dài, kiểu và xử lý lỗi.

Ghi rõ operator bị loại và lý do. Không dùng một danh sách operator rút gọn cho toàn bộ hệ thống nếu module có rủi ro khác nhau.

### 12.2. Mutant sampling

Nếu có quá nhiều mutant, có thể lấy mẫu theo operator, module, độ phức tạp hoặc mức rủi ro. Mẫu cần đủ đa dạng và có phương pháp chọn rõ.

Lấy mẫu ngẫu nhiên đơn thuần có thể bỏ qua một vùng nhỏ nhưng rất quan trọng. Nên phân tầng theo component/risk class rồi chọn mẫu trong từng nhóm, đồng thời giữ một số mutant trọng yếu bắt buộc.

### 12.3. Test selection và early termination

Chạy test liên quan trước. Khi một test kill mutant, dừng các test còn lại nếu mục tiêu là tính kill status. Cần bảo đảm test có thể được chạy ổn định và kết quả không phụ thuộc thứ tự hoặc side effect còn sót.

### 12.4. Incremental mutation testing

Chỉ tạo hoặc chạy lại mutant ở vùng bị ảnh hưởng bởi thay đổi và dependency liên quan. Giữ kết quả cũ cho code không đổi nếu build, tool, test và môi trường không thay đổi theo cách làm mất hiệu lực cache.

Khi thay đổi compiler, mutation engine, test fixture hoặc test suite, kết quả cũ có thể không còn so sánh trực tiếp được. Ghi phiên bản và điều kiện cache.

### 12.5. Parallel execution

Có thể chạy mutant độc lập song song nếu môi trường hỗ trợ. Đánh giá:

- Số worker và CPU/memory.
- Khả năng cô lập database và file.
- License hoặc giới hạn tài nguyên.
- Thời gian startup mỗi worker.
- Tranh chấp tài nguyên làm tăng flaky.
- Khả năng gom log và tái lập.

Tăng số worker không luôn giảm thời gian tuyến tính. Khi database hoặc dịch vụ dùng chung bị quá tải, chạy song song có thể làm kết quả kém ổn định.

### 12.6. Compile optimization và mutant schemata

Một số công cụ có thể giảm chi phí bằng cách biên dịch theo nhóm hoặc dùng kỹ thuật chèn điều kiện mutation vào cùng một build. Cách triển khai phụ thuộc ngôn ngữ và tool. Cần xác minh kết quả tương đương với cách chạy mutant riêng, nhất là khi có tối ưu hóa compiler hoặc side effect.

### 12.7. Loại bỏ mutant vô nghĩa theo quy tắc

Có thể bỏ operator không phù hợp với ngữ cảnh, chẳng hạn thay toán tử số học trong đoạn không thể thực thi hoặc tạo thay đổi luôn bị compiler từ chối. Tuy nhiên, phải phân biệt invalid mutant với equivalent mutant và ghi rõ bộ lọc.

## 13. Xử lý equivalent mutant và mutant khó phân loại

Equivalent mutant có thể làm sai lệch mutation score nếu không được quản lý. Việc chứng minh tương đương thường khó hơn nhìn qua một vài test.

### 13.1. Equivalent mutant

Mutant tương đương nếu không có đầu vào thuộc miền hợp lệ nào làm hành vi quan sát được khác chương trình gốc, theo phạm vi và mô hình được xét.

Ví dụ, thay đổi một nhánh không thể đạt do invariant được bảo đảm ở mọi đường gọi có thể tạo mutant tương đương trong miền đó. Nhưng cần chứng minh invariant thực sự được bảo đảm, không chỉ vì test hiện tại chưa tạo được dữ liệu.

### 13.2. Không nhầm equivalent với survived

- **Survived:** có thể có đầu vào phân biệt nhưng test chưa phát hiện.
- **Equivalent:** không có đầu vào trong miền được xét làm đổi hành vi quan sát.
- **No coverage:** test chưa đi tới mutation point.
- **Unclear:** chưa đủ bằng chứng để kết luận.

Không gắn nhãn equivalent chỉ để cải thiện mutation score.

### 13.3. Cách đánh giá equivalent

1. Xác định mutation point và biểu thức bị thay đổi.
2. Xác định miền đầu vào và điều kiện gọi.
3. Tìm điều kiện khiến original và mutant khác nhau.
4. Kiểm tra điều kiện đó có thể xảy ra theo schema và business rule không.
5. Kiểm tra khác biệt có thể quan sát ở output, trạng thái hoặc side effect không.
6. Ghi bằng chứng hoặc lý do chưa thể chứng minh.

Nếu không thể chứng minh, giữ trạng thái unresolved hoặc survived theo quy ước, không tự loại khỏi mẫu số.

### 13.4. Timeout và flaky

Timeout có thể do mutant gây vòng lặp hoặc xử lý chậm, nhưng cũng có thể do môi trường quá tải. Chạy lại với cùng input, cùng cấu hình và baseline để phân biệt. Test flaky không nên được dùng làm bằng chứng kill đáng tin.

## 14. Ví dụ thực tế: ưu tiên mutation cho quy tắc tính phí

Giả sử một hệ thống thương mại có quy tắc:

- Giỏ hàng từ 500.000 đồng trở lên được miễn phí giao hàng ở khu vực đủ điều kiện.
- Khách hàng phải có quyền sử dụng ưu đãi.
- Phí giao hàng không được âm.
- Tổng thanh toán bằng subtotal cộng phí trừ ưu đãi theo quy tắc làm tròn.

Đây là ví dụ minh họa; dự án thực tế phải dùng business rule đã phê duyệt.

### 14.1. Các mutant có thể sinh

| ID | Mutation | Rủi ro nếu sống sót |
|---|---|---|
| M-01 | `subtotal >= 500000` thành `subtotal > 500000` | Tính phí sai đúng tại ngưỡng |
| M-02 | Bỏ kiểm tra khu vực đủ điều kiện | Miễn phí sai khu vực hoặc tính phí sai |
| M-03 | Đảo điều kiện quyền ưu đãi | Người không đủ quyền được hưởng ưu đãi |
| M-04 | `subtotal + shipping - discount` thành `subtotal + shipping + discount` | Tổng thanh toán sai |
| M-05 | Bỏ giới hạn phí không âm | Dữ liệu phí sai có thể làm giảm tổng |
| M-06 | Bỏ bước làm tròn theo currency | Sai lệch tiền tệ |

### 14.2. Đánh giá ưu tiên

M-03 có thể là Critical nếu làm người không đủ quyền được hưởng ưu đãi hoặc truy cập quyền lợi. M-04 và M-06 có rủi ro tài chính cao. M-01 dễ kiểm tra bằng một test tại đúng ngưỡng, nên có giá trị phát hiện cao với chi phí thấp. M-02 cần test kết hợp subtotal và khu vực. M-05 cần xác định phí âm có thể đi vào hệ thống qua nguồn nào.

### 14.3. Chọn test trước

| Test | Dữ liệu | Mutant dự kiến có thể kill |
|---|---|---|
| T-01 | Đủ quyền, khu vực hợp lệ, subtotal đúng 500.000 | M-01 |
| T-02 | Đủ quyền, khu vực hợp lệ, subtotal 499.999 | M-01, có thể M-02 tùy rule |
| T-03 | Đủ quyền, khu vực không đủ điều kiện | M-02 |
| T-04 | Không đủ quyền, các điều kiện khác đều đạt | M-03 |
| T-05 | Discount dương, kiểm tra tổng cuối | M-04 |
| T-06 | Phí ở miền biên và nguồn dữ liệu không hợp lệ | M-05 |
| T-07 | Giá trị tiền có phần lẻ hoặc nhiều dòng | M-06 |

Đây là mapping dự kiến để thiết kế test. Chỉ ghi mutant đã bị kill sau khi thực thi và quan sát kết quả thực tế.

### 14.4. Assertion cần thiết

Không chỉ kiểm tra response “thành công”. Với T-01, assert phí giao hàng bằng 0 và tổng thanh toán đúng. Với T-04, assert ưu đãi bị từ chối, không ghi giao dịch ưu đãi và không thay đổi số tiền. Với T-05, assert công thức tổng và các thành phần riêng biệt.

### 14.5. Chọn lịch chạy

Trong pull request thay đổi công thức phí, chạy M-01, M-04, M-06 và các test liên quan trước. Trước phát hành, mở rộng sang M-02, M-03, M-05 và các vùng tích hợp. Nếu quyền ưu đãi vừa được thay đổi, đưa M-03 lên nhóm ưu tiên cao nhất bất kể lịch mặc định.

## 15. Ví dụ thực tế: ưu tiên mutation cho phân quyền

Giả sử API cho phép xem chi tiết đơn nếu người gọi đã xác thực và là chủ sở hữu hoặc có vai trò hỗ trợ được cấp quyền trong phạm vi tổ chức.

```text
allowed = authenticated AND (isOwner OR supportRoleInSameTenant)
```

Các mutation đáng quan tâm:

- Bỏ `authenticated`.
- Đổi `AND` thành `OR`.
- Bỏ `isOwner`.
- Bỏ kiểm tra cùng tenant.
- Đảo kết quả `supportRoleInSameTenant`.
- Trả `true` khi lookup quyền gặp lỗi.

Các mutant này có thể gây lộ dữ liệu. Ưu tiên cao ngay cả khi code ít được gọi hoặc test tích hợp tốn kém.

Test nên dùng ít nhất hai tenant, hai người dùng, một chủ sở hữu, một người không sở hữu và một support role ở cùng/khác tenant. Assertion cần xác minh response không tiết lộ dữ liệu, không phát sinh side effect và audit event theo chính sách. Chỉ kiểm tra HTTP 403 hoặc 200 có thể chưa đủ nếu response hoặc log vẫn rò rỉ thông tin.

## 16. Lập kế hoạch theo ngân sách thời gian

Một chiến dịch mutation có thể được chia theo nhiều tầng. Mỗi tầng có mục tiêu và ngưỡng dừng khác nhau.

### 16.1. Tầng phản hồi nhanh trong pull request

Mục tiêu là phát hiện sớm lỗi trong code vừa thay đổi:

- Chọn mutation point trong diff và dependency gần.
- Chọn operator có liên quan trực tiếp đến rule.
- Chạy test nhanh có reachability và assertion phù hợp.
- Dừng mutant sau khi có kill đáng tin.
- Báo mutant chưa chạy hoặc chưa có kết quả.

Không tuyên bố đây là mutation score toàn module nếu chỉ chạy một tập con.

### 16.2. Tầng tích hợp chính

Chạy các mutant rủi ro cao của module và test liên quan. Có thể bao gồm test API, repository hoặc integration cần thiết để quan sát side effect. Tầng này phù hợp với pipeline chính nếu thời gian được kiểm soát.

### 16.3. Tầng mở rộng theo lịch

Chạy tập rộng hơn, nhiều operator và nhiều test. Dùng để tìm khoảng trống lâu dài, đánh giá xu hướng mutation score và cập nhật test suite.

### 16.4. Tầng trước phát hành

Tập trung vào các rule trọng yếu, thay đổi gần đây, defect đã sửa và vùng có rủi ro còn lại. Có thể chạy các test tích hợp tốn kém hơn trong môi trường ổn định.

### 16.5. Ví dụ ngân sách

Giả sử nhóm có ngân sách 30 phút cho mutation job trong pull request. Một kế hoạch có thể dành:

- 5 phút cho sinh mutant và compile ở vùng thay đổi.
- 15 phút cho mutant Critical/High và test nhanh liên quan.
- 5 phút cho mutant bổ sung theo lịch sử lỗi.
- 5 phút dự phòng cho retry hoặc triage sơ bộ.

Các con số chỉ là ví dụ để lập kế hoạch. Cần đo thực tế và điều chỉnh. Nếu compile chiếm phần lớn thời gian, tối ưu build có thể đem lại lợi ích lớn hơn giảm số test.

## 17. Theo dõi và báo cáo kết quả ưu tiên

Một báo cáo hữu ích phải cho biết cả kết quả mutation lẫn cách chọn phạm vi.

### 17.1. Thông tin tối thiểu

- Build/commit và phiên bản mutation tool.
- Module hoặc vùng code được chọn.
- Requirement/risk ID liên quan.
- Operator và mutation point.
- Lý do ưu tiên hoặc loại trừ.
- Ước lượng và thời gian thực tế.
- Test đã chạy.
- Kết quả mutant.
- Lý do unresolved hoặc equivalent.
- Rủi ro còn lại và kế hoạch tiếp theo.

### 17.2. Báo cáo theo mức rủi ro

| Nhóm | Tổng mutant hợp lệ | Killed | Survived | Equivalent đã xác nhận | Chưa chạy |
|---|---:|---:|---:|---:|---:|
| Critical |  |  |  |  |  |
| High |  |  |  |  |  |
| Medium |  |  |  |  |  |
| Low |  |  |  |  |  |

Bảng trống là mẫu báo cáo. Khi điền, xác định rõ cách phân loại và mẫu số. Không dùng tổng mutation score để che việc mutant Critical còn sống sót.

### 17.3. Báo cáo theo chi phí

Theo dõi:

- Thời gian tạo mutant.
- Thời gian compile/build.
- Thời gian chạy test.
- Số test trung bình mỗi mutant.
- Tỷ lệ early kill.
- Tỷ lệ timeout, flaky và lỗi hạ tầng.
- Thời gian triage equivalent mutant.
- Chi phí tài nguyên hoặc worker.

Các số liệu này giúp biết chiến lược ưu tiên có thực sự tiết kiệm thời gian mà vẫn giữ vùng rủi ro quan trọng hay không.

### 17.4. Không chỉ báo cáo một phần trăm

Mutation score cần được đặt cạnh risk-weighted view, số mutant Critical/High survived, phạm vi chưa chạy và chất lượng assertion. Nếu có thể, báo cáo cả trend theo phiên bản để xem chất lượng test suite cải thiện hay suy giảm.

## 18. Những cách tối ưu sai cần tránh

| Cách làm sai | Hệ quả | Cách xử lý đúng |
|---|---|---|
| Chỉ chạy mutant rẻ nhất | Bỏ qua vùng có hậu quả cao | Kết hợp rủi ro và chi phí |
| Chỉ tối đa hóa mutation score | Tối ưu số lượng thay vì giá trị | Báo theo risk class và requirement |
| Loại mọi mutant khó kill là equivalent | Tăng score giả tạo | Chỉ loại khi có bằng chứng tương đương |
| Dùng diff-only cho mọi mục tiêu | Bỏ sót lỗi ở dependency không đổi | Bổ sung vùng phụ thuộc và chiến dịch rộng |
| Chạy test không có assertion mạnh | Mutant sống sót hoặc bị kill ngẫu nhiên | Kiểm tra output, state và side effect |
| Chạy toàn suite cho mọi mutant | Chi phí cao và phản hồi chậm | Test selection, early termination và tầng chạy |
| Parallel quá mức | Flaky do tranh chấp tài nguyên | Đo năng lực môi trường và cô lập state |
| Dùng cache không kiểm soát | Kết quả cũ không còn hợp lệ | Gắn cache với build, test và tool version |
| Bỏ mutant timeout mà không điều tra | Có thể bỏ sót lỗi hiệu năng | Phân biệt timeout do target và hạ tầng |
| Báo 100% trên tập con | Người đọc hiểu nhầm phạm vi | Ghi rõ denominator và mutant chưa chạy |
| Dùng cùng thang điểm cho mọi module | Rủi ro bị đánh giá sai | Tailor theo hậu quả và quy tắc miền |

## 19. Quy trình ưu tiên mutation theo rủi ro và chi phí

1. **Xác định phạm vi:** module, commit, component và requirement cần đánh giá.
2. **Lập bản đồ rủi ro:** tác động, khả năng xảy ra, phơi nhiễm, khả năng phát hiện và phục hồi.
3. **Liên kết mutation point:** operator và vị trí code với rule hoặc risk ID.
4. **Chọn operator có ý nghĩa:** dùng operator tổng quát và domain-specific theo miền.
5. **Ước lượng chi phí:** generation, compile, setup, test execution, retry và triage.
6. **Xếp nhóm:** Critical/High/Medium/Low và Low/Medium/High cost.
7. **Chọn test:** dùng coverage map, kill history và test selection cho từng mutant.
8. **Lập lịch:** fast PR, integration, scheduled và pre-release.
9. **Thực thi:** lưu test đã chạy, dừng sớm khi đủ điều kiện và ghi rõ phần chưa chạy.
10. **Phân loại kết quả:** killed, survived, equivalent, no coverage, invalid, timeout hoặc unresolved.
11. **Cải thiện suite:** bổ sung test, dữ liệu biên, assertion và regression.
12. **Review chiến lược:** so sánh giá trị phát hiện với chi phí và điều chỉnh ngân sách.

## 20. Checklist trước khi chốt kế hoạch mutation

- [ ] Phạm vi module, commit và yêu cầu cần kiểm tra đã rõ.
- [ ] Mutation point được liên kết với requirement hoặc risk ID.
- [ ] Tác động, khả năng xảy ra, phơi nhiễm và khả năng phục hồi đã được xem xét.
- [ ] Operator được chọn theo ngữ nghĩa code và rủi ro miền.
- [ ] Mutant Critical/High có lý do ưu tiên rõ ràng.
- [ ] Chi phí generation, compile, test, setup và triage được ước lượng.
- [ ] Test selection có bằng chứng reachability và assertion phù hợp.
- [ ] Kill matrix được cập nhật từ kết quả chạy thực tế.
- [ ] Early termination không bị nhầm với chạy toàn bộ test suite.
- [ ] Diff-based scope có xem xét dependency và giới hạn.
- [ ] Sampling có phân tầng và giữ mutant trọng yếu.
- [ ] Parallel execution không làm mất tính cô lập hoặc ổn định.
- [ ] Equivalent mutant chỉ được loại khi có căn cứ.
- [ ] No coverage, invalid, timeout và infrastructure error được phân loại riêng.
- [ ] Mutation score có mẫu số và quy ước rõ.
- [ ] Mutant Critical/High survived được xử lý hoặc chấp nhận rủi ro có chủ đích.
- [ ] Phạm vi chưa chạy và rủi ro còn lại được báo cáo.
- [ ] Regression test được bổ sung cho lỗi đã xác nhận.

Ưu tiên mutation theo rủi ro và chi phí giúp mutation testing tập trung vào những thay đổi có thể gây hậu quả đáng kể, đồng thời giữ thời gian phản hồi ở mức phù hợp. Hãy dùng rủi ro để xác định điều cần kiểm tra, dùng chi phí để chọn cách và thời điểm chạy, rồi dùng bằng chứng thực thi để quyết định bộ test có đủ nhạy hay không. Một chiến dịch nhỏ nhưng nhắm đúng quy tắc trọng yếu có thể đem lại thông tin hữu ích hơn một chiến dịch lớn chỉ tối ưu số mutant hoặc một mutation score tổng hợp.
