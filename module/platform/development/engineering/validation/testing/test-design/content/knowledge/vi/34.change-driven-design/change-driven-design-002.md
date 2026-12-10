# Xác định test cần thêm, sửa, giữ lại hoặc loại bỏ

Mỗi thay đổi trong sản phẩm đều có thể làm thay đổi phạm vi kiểm thử. Một yêu cầu mới có thể tạo nhánh hành vi chưa được kiểm tra; một lỗi vừa sửa cần test hồi quy; một thay đổi API có thể làm nhiều consumer bị ảnh hưởng; một đợt refactor có thể không đổi hành vi nhưng vẫn tác động đến những đường đi quan trọng. Nếu chỉ chạy lại toàn bộ test mà không phân tích, nhóm có thể tốn thời gian và khó nhận biết phần nào thực sự cần được xác minh. Nếu chỉ chạy test sát dòng code vừa sửa, nhóm có thể bỏ sót ảnh hưởng lan truyền qua module, dữ liệu hoặc hợp đồng tích hợp.

**Thiết kế kiểm thử theo thay đổi (change-driven test design)** là cách phân tích thay đổi rồi quyết định test nào cần thêm, sửa, giữ lại hoặc loại bỏ. Quyết định phải dựa trên yêu cầu, hành vi, phụ thuộc, rủi ro và bằng chứng bao phủ. Mục tiêu là chọn tập test đủ sức xác minh hành vi mới và bảo vệ hành vi hiện có, đồng thời duy trì bộ test có giá trị, ổn định và có thể truy vết.

Trong module **VALIDATION_TESTING_TEST_DESIGN**, test case cần có đầu vào, expected result và liên kết rõ với yêu cầu hoặc quy tắc nghiệp vụ. Vì vậy, khi sản phẩm thay đổi, nhóm không chỉ cập nhật script. Nhóm cần xác định quy tắc nào đổi, quy tắc nào vẫn phải đúng, khoảng trống nào xuất hiện và test nào không còn đại diện cho hành vi được hỗ trợ.

## 1. Vì sao phải thiết kế test theo thay đổi?

Một thay đổi thường ảnh hưởng nhiều hơn phần code trực tiếp được chỉnh sửa. Ví dụ sửa cách tính giảm giá có thể tác động đến:

- Tổng tiền đơn hàng.
- Thuế và phí vận chuyển.
- Giới hạn sử dụng coupon.
- Hoàn tiền và hủy đơn.
- Báo cáo doanh thu.
- API trả chi tiết đơn.
- Event gửi sang hệ thống kho hoặc thanh toán.

Một test chỉ kiểm tra hàm tính giảm giá có thể xác minh quy tắc cục bộ, nhưng chưa đủ để chứng minh workflow checkout và các consumer vẫn đúng.

Ngược lại, không phải thay đổi nào cũng cần chạy mọi test trong repository. Nếu một thay đổi chỉ ảnh hưởng đến parser nội bộ và dependency graph rõ, nhóm có thể chọn unit, component và một số integration test liên quan trước; các bộ regression rộng hơn có thể chạy ở giai đoạn khác theo chính sách CI.

Thiết kế theo thay đổi giúp trả lời bốn câu hỏi:

1. Hành vi nào mới xuất hiện hoặc thay đổi?
2. Những hành vi nào phải tiếp tục hoạt động như trước?
3. Test hiện tại nào còn đúng, test nào cần cập nhật và test nào đã mất mục đích?
4. Cần thêm bằng chứng nào để giảm rủi ro của thay đổi?

## 2. Bốn quyết định đối với test

Mỗi test liên quan đến thay đổi nên được phân loại thành một trong bốn hành động.

| Hành động | Khi nào chọn | Kết quả mong muốn |
|---|---|---|
| **Thêm (Add)** | Hành vi mới, nhánh mới, lỗi chưa được bảo vệ hoặc rủi ro mới chưa có test phù hợp | Tạo test mới với input, expected result và traceability |
| **Sửa (Modify)** | Quy tắc, contract, dữ liệu, setup hoặc expected result đã thay đổi có chủ đích | Cập nhật test để phản ánh yêu cầu mới và vẫn kiểm tra đúng invariant |
| **Giữ (Keep)** | Test vẫn bảo vệ hành vi không đổi hoặc một invariant còn hiệu lực | Duy trì test và xác nhận nó vẫn chạy ở phạm vi phù hợp |
| **Loại bỏ (Remove)** | Hành vi đã bị loại khỏi sản phẩm, test không còn mục đích hoặc có test thay thế bao phủ tương đương với bằng chứng rõ | Xóa test có kiểm soát và cập nhật traceability |

Không nên coi bốn hành động này là các bước tuần tự bắt buộc. Một thay đổi có thể khiến nhóm thêm test mới, sửa một số test, giữ phần lớn suite và loại bỏ một test đã lỗi thời.

### 2.1. Add không có nghĩa là thêm một test cho mỗi dòng code

Test mới nên bảo vệ một hành vi hoặc rủi ro chưa được bao phủ. Một nhánh code mới có thể đã được kiểm tra bởi test hiện tại ở cấp API hoặc integration. Trước khi thêm, cần xem test hiện có đã đi qua hành vi đó với oracle đủ mạnh chưa.

Ngược lại, code coverage có thể tăng nhưng vẫn thiếu test có ý nghĩa nếu test chỉ chạy qua nhánh mà không xác minh kết quả. Quyết định Add phải xuất phát từ khoảng trống hành vi, không chỉ từ phần trăm coverage.

### 2.2. Modify không có nghĩa là sửa để test xanh

Khi test fail sau một thay đổi, trước tiên cần xác định:

- Sản phẩm có hành vi sai không?
- Yêu cầu đã thay đổi có được phê duyệt không?
- Test đang dùng expected result cũ hay oracle sai?
- Setup hoặc dữ liệu có còn hợp lệ không?
- Test fail do lỗi môi trường hoặc tính không ổn định?

Chỉ cập nhật expected result khi hành vi mới là chủ đích và được yêu cầu xác nhận. Nếu sản phẩm vi phạm invariant, cần giữ test fail và báo lỗi thay vì làm yếu assertion.

### 2.3. Keep là một quyết định có chủ đích

Giữ test không phải bỏ qua nó. Cần biết test đó bảo vệ yêu cầu nào, rủi ro nào và vì sao thay đổi hiện tại không làm mất giá trị của nó.

Một test có thể không chạm trực tiếp vào code vừa sửa nhưng vẫn bảo vệ contract của module hoặc hành vi của consumer. Nếu dependency graph cho thấy đường đi bị ảnh hưởng, test cần được chạy hoặc được đưa vào tập regression phù hợp.

### 2.4. Remove cần bằng chứng

Không xóa test chỉ vì:

- Test đang fail.
- Test chạy chậm.
- Test khó sửa.
- Test không nằm trong phần code vừa thay đổi.
- Test chưa từng bắt lỗi gần đây.

Trước khi loại bỏ, cần xác định yêu cầu đã hết hiệu lực, hành vi không còn được hỗ trợ hoặc test đã được thay thế bởi một test khác có oracle và phạm vi bao phủ tương đương hoặc tốt hơn.

## 3. Bắt đầu bằng việc hiểu thay đổi

Phân tích test bắt đầu từ mô tả thay đổi và mục đích nghiệp vụ, không bắt đầu bằng danh sách file đã sửa.

Thông tin cần thu thập:

- Requirement hoặc issue liên quan.
- Mục tiêu và lý do thay đổi.
- Hành vi trước và sau.
- API, event, schema hoặc giao diện bị tác động.
- Module và dependency liên quan.
- Dữ liệu được đọc, ghi hoặc chuyển đổi.
- Quyền truy cập và vai trò liên quan.
- Các trường hợp lỗi và trạng thái trung gian.
- Rủi ro đã biết và điều kiện triển khai.

### 3.1. Viết mô tả before/after

Một mô tả ngắn giúp xác định chính xác điều gì đã đổi.

Ví dụ:

~~~text
Before:
Coupon có thể được áp dụng nhiều lần cho cùng một khách hàng
trong một ngày.

After:
Mỗi khách hàng chỉ được áp dụng coupon một lần trong ngày.

Invariant cần giữ:
- Tổng số lần áp dụng theo customer và coupon trong ngày <= 1.
- Request retry của cùng thao tác không tạo lượt dùng thứ hai.
- Khách hàng khác vẫn có thể dùng coupon theo quota chung.
~~~

Mô tả này cho thấy cần test hành vi mới, retry, phạm vi khách hàng và quota. Chỉ sửa test happy path “áp coupon thành công” là chưa đủ.

### 3.2. Phân biệt thay đổi chủ đích và tác động phụ

Một thay đổi có thể làm thay đổi một số kết quả có chủ đích. Những hành vi còn lại phải giữ nguyên.

Ví dụ thay đổi quy tắc phí giao hàng:

- Có chủ đích: ngưỡng miễn phí tăng từ 300.000 lên 400.000.
- Không có chủ đích: thuế bị tính trên phí giao hàng hai lần.
- Không có chủ đích: đơn đã thanh toán bị tính lại phí khi mở trang chi tiết.

Test cần xác minh cả phần thay đổi và các invariant không đổi.

## 4. Phân tích phạm vi tác động

Change impact analysis xác định thành phần, hành vi và test có khả năng bị ảnh hưởng bởi một thay đổi.

Có thể xem xét theo các chiều:

1. Requirement và business rule.
2. Module, package và service.
3. API, event và schema.
4. Dữ liệu và migration.
5. Quyền truy cập và tenant scope.
6. State transition và workflow.
7. Dependency ngoài.
8. Hạ tầng, cấu hình và feature flag.
9. Quan sát vận hành như log, metric và alert.

### 4.1. Impact trực tiếp

Impact trực tiếp là hành vi hoặc thành phần được thay đổi rõ ràng.

Ví dụ:

- Hàm tính phí giao hàng.
- Endpoint tạo đơn hàng.
- Trường đếm lượt dùng coupon.
- Event xác nhận đơn hàng.
- Quy tắc quyền đọc hóa đơn.

Test trực tiếp thường là nhóm đầu tiên cần xem xét.

### 4.2. Impact gián tiếp

Impact gián tiếp xuất hiện ở consumer, dữ liệu hoặc workflow phụ thuộc vào thành phần thay đổi.

Ví dụ:

- Một API thay đổi trường response có thể ảnh hưởng mobile app và integration partner.
- Một migration đổi kiểu dữ liệu có thể ảnh hưởng báo cáo và job nền.
- Một thay đổi trạng thái đơn hàng có thể ảnh hưởng email, kho và hoàn tiền.
- Một thay đổi cache key có thể ảnh hưởng invalidation và tenant isolation.

Impact gián tiếp thường là nơi regression lọt qua nếu chỉ chạy test của module được sửa.

### 4.3. Lập bản đồ dependency

Một sơ đồ đơn giản:

~~~text
Checkout API
    |
    v
Pricing Service -----> Coupon Store
    |
    v
Order Database
    |
    +-----> OrderConfirmed event
                 |
                 +-----> Inventory Consumer
                 |
                 +-----> Notification Consumer
                 |
                 +-----> Analytics Pipeline
~~~

Nếu thay đổi ở Pricing Service, cần xem test của checkout, coupon store và các luồng downstream có phụ thuộc kết quả giá hay không. Không nhất thiết mọi consumer đều cần chạy nếu contract không liên quan, nhưng quyết định bỏ qua phải có căn cứ.

### 4.4. Dependency graph tĩnh và động

Có thể dùng:

- Static dependency: import, call graph, package dependency và schema reference.
- Runtime dependency: trace, service map, message subscription và telemetry.
- Requirement dependency: liên kết giữa business rule, feature và test.
- Data dependency: bảng, view, event field và migration.

Không một nguồn nào đầy đủ tuyệt đối. Static graph có thể không thấy dynamic dispatch hoặc dependency cấu hình; runtime trace có thể bỏ sót đường ít được sử dụng; requirement map có thể cũ. Kết hợp các nguồn giúp giảm điểm mù.

## 5. Đánh giá rủi ro của thay đổi

Không phải mọi test có liên quan đều có mức ưu tiên giống nhau. Cần xếp hạng theo hậu quả, khả năng xảy ra và phạm vi ảnh hưởng.

Các yếu tố thường xét:

- Impact: hậu quả nếu hành vi sai.
- Likelihood: khả năng thay đổi gây lỗi.
- Blast radius: số module, người dùng hoặc giao dịch bị ảnh hưởng.
- Change complexity: độ phức tạp và số dependency.
- Data criticality: mức độ quan trọng của dữ liệu.
- Detectability: khả năng phát hiện lỗi trước production.
- Reversibility: khả năng rollback hoặc khôi phục.
- Usage frequency: mức độ thường xuyên của hành vi.

Một cách chấm đơn giản:

\[
\text{Risk score} = \text{Impact} \times \text{Likelihood}
\]

Có thể dùng thang 1-5 cho mỗi yếu tố. Đây là công cụ sắp xếp ưu tiên, không phải xác suất thống kê nếu nhóm chưa hiệu chuẩn dữ liệu.

### 5.1. Ví dụ phân loại rủi ro

| Thay đổi | Impact | Likelihood | Ưu tiên gợi ý |
|---|---:|---:|---|
| Sửa typo trên trang trợ giúp | 1 | 1 | Thấp |
| Thêm trường optional vào API response | 3 | 2 | Trung bình |
| Đổi cách tính tổng tiền | 5 | 3 | Cao |
| Thay đổi logic cấp quyền tenant | 5 | 4 | Rất cao |
| Migration đổi khóa nghiệp vụ của dữ liệu lớn | 5 | 4 | Rất cao |

Điểm số cần được giải thích bằng bối cảnh. Một thay đổi có impact cao nhưng likelihood thấp vẫn có thể cần test sâu vì hậu quả lớn.

### 5.2. Ưu tiên theo đường đi quan trọng

Khi thời gian hạn chế, ưu tiên test bảo vệ:

- Dữ liệu tài chính hoặc dữ liệu không thể tái tạo.
- Phân quyền và ranh giới tenant.
- Giao dịch và tính nhất quán.
- Workflow doanh thu hoặc nghiệp vụ cốt lõi.
- API contract của consumer bên ngoài.
- Khả năng phục hồi sau lỗi.
- Các lỗi từng xảy ra trong cùng vùng code.

Không nên ưu tiên chỉ dựa trên số dòng code thay đổi.

## 6. Chọn test theo tác động thay đổi

Có nhiều nguồn để chọn test:

- Test gắn trực tiếp với requirement thay đổi.
- Test gắn với component hoặc module được sửa.
- Test của consumer và dependency liên quan.
- Test bảo vệ invariant dùng chung.
- Test cho boundary và negative case của quy tắc mới.
- Test hồi quy của bug đã sửa.
- Test tích hợp cho data flow hoặc side effect.
- Test phi chức năng nếu thay đổi có thể ảnh hưởng latency, throughput, security hoặc reliability.

### 6.1. Requirement-based selection

Tìm các test liên kết với requirement hoặc business rule bị thay đổi. Đây là cách phù hợp khi traceability được duy trì tốt.

Hạn chế: requirement map có thể thiếu hoặc lỗi thời. Cần đối chiếu với code, API contract và runtime dependency.

### 6.2. Code-based selection

Dùng file, function, branch hoặc module thay đổi để tìm test có thể đi qua phần code đó.

Hạn chế:

- Test có thể chạy qua code nhưng không kiểm tra expected result quan trọng.
- Code thay đổi có thể ảnh hưởng consumer chưa có mapping.
- Một thay đổi schema hoặc cấu hình có thể không thể hiện đầy đủ qua diff code.

### 6.3. Dependency-based selection

Chọn test của các thành phần gọi vào, gọi ra hoặc chia sẻ dữ liệu với vùng thay đổi. Có thể dựa trên call graph, service map, event consumer và data dependency.

Hạn chế: dependency động hoặc ít chạy có thể không xuất hiện trong dữ liệu quan sát.

### 6.4. Risk-based selection

Chọn test theo hậu quả và khả năng lỗi, kể cả khi code không thay đổi trực tiếp. Ví dụ thay đổi database driver có thể ảnh hưởng mọi luồng giao dịch sử dụng connection pool.

### 6.5. Kết hợp nhiều phương pháp

Một lựa chọn test đáng tin cậy thường kết hợp requirement, code, dependency và risk. Nếu một test được chọn bởi nhiều nguồn, mức ưu tiên có thể cao hơn; nếu không có test nào được chọn cho một rủi ro quan trọng, đó là dấu hiệu cần tạo test mới.

## 7. Khi nào cần thêm test?

Chọn Add khi thay đổi tạo ra hành vi chưa có test đủ mạnh.

Các tình huống phổ biến:

- Thêm chức năng hoặc business rule mới.
- Thêm nhánh điều kiện hoặc trạng thái mới.
- Sửa bug chưa có regression test.
- Thêm một ràng buộc dữ liệu.
- Thay đổi quyền hoặc scope truy cập.
- Thêm dependency hoặc side effect.
- Thêm một loại payload hoặc định dạng mới.
- Thay đổi retry, timeout hoặc recovery behavior.
- Phát hiện khoảng trống ở boundary, negative path hoặc concurrency.

### 7.1. Test cho yêu cầu mới

Với một requirement mới, tối thiểu cần xác định:

- Happy path.
- Validation và negative path.
- Boundary hoặc equivalence class có liên quan.
- State transition nếu có trạng thái.
- Permission và tenant boundary nếu có dữ liệu được bảo vệ.
- Side effect và persistence.
- Retry hoặc duplicate nếu thao tác có thể được gửi lại.
- Tích hợp với consumer nếu contract thay đổi.

Không phải mọi yêu cầu đều cần mọi nhóm. Chọn theo bản chất quy tắc và rủi ro.

### 7.2. Test cho bug fix

Một bug fix nên có regression test tái hiện lỗi trước khi sửa và xác minh hành vi đúng sau khi sửa.

Test nên:

1. Dùng dữ liệu và điều kiện đã gây lỗi.
2. Tái hiện failure trên phiên bản cũ nếu có thể.
3. Xác minh expected result sau fix.
4. Kiểm tra biến thể gần lỗi để tránh fix quá hẹp.
5. Liên kết với issue hoặc defect ID.

Nếu không thể tái hiện trên phiên bản cũ do môi trường hoặc dependency, vẫn cần lưu bằng chứng và mô tả lý do.

### 7.3. Test cho rủi ro mới

Thay đổi có thể mở ra rủi ro chưa được nêu thành requirement. Ví dụ chuyển xử lý từ đồng bộ sang bất đồng bộ có thể tạo nguy cơ message giao lặp, thứ tự sai hoặc backlog tăng.

Nhóm cần bổ sung test cho:

- Duplicate delivery.
- Out-of-order event.
- Retry và dead-letter.
- Timeout và cancellation.
- Consistency giữa trạng thái chấp nhận và trạng thái hoàn tất.
- Queue lag và resource saturation nếu có ảnh hưởng hiệu năng.

## 8. Khi nào cần sửa test?

Chọn Modify khi test hiện tại vẫn có mục đích nhưng một phần điều kiện hoặc expected result đã thay đổi.

Các lý do:

- Business rule thay đổi.
- API schema hoặc status code thay đổi có chủ đích.
- State transition được bổ sung hoặc bỏ.
- Dữ liệu setup không còn hợp lệ.
- Oracle cần kiểm tra invariant mới.
- Test cần đi qua một dependency hoặc configuration mới.
- Test cần tách thành các test nhỏ hơn để failure dễ chẩn đoán.

### 8.1. Sửa input và fixture

Nếu sản phẩm bổ sung field bắt buộc, fixture cũ có thể không còn hợp lệ. Cần cập nhật dữ liệu test nhưng không được làm mất các biến thể quan trọng.

Ví dụ:

~~~json
{"customerId":"C-01","amount":100000}
~~~

Sau thay đổi:

~~~json
{
  "customerId":"C-01",
  "amount":100000,
  "currency":"VND"
}
~~~

Nếu currency là field bắt buộc, cần thêm test thiếu currency, currency không hỗ trợ và currency hợp lệ. Chỉ thêm currency mặc định vào mọi fixture có thể làm suite xanh nhưng bỏ sót validation mới.

### 8.2. Sửa expected result

Expected result chỉ nên đổi khi requirement mới được xác nhận. Hãy lưu:

- Requirement hoặc decision ID.
- Giá trị trước và sau.
- Lý do thay đổi.
- Test bị ảnh hưởng.
- Các invariant vẫn phải giữ.

Nếu expected result thay đổi nhưng không có requirement hoặc quyết định được truy vết, cần xem đó là một câu hỏi chưa được giải quyết.

### 8.3. Tách test khi mục tiêu bị trộn

Một test cũ có thể kiểm tra nhiều quy tắc. Khi thay đổi chỉ ảnh hưởng một phần, tách test có thể giúp:

- Failure chỉ ra quy tắc bị vi phạm.
- Fixture đơn giản hơn.
- Test có thể chạy ở tầng thấp hơn.
- Traceability chính xác hơn.

Tuy nhiên không tách chỉ để tăng số lượng test. Mỗi test mới phải có mục tiêu và oracle riêng.

## 9. Khi nào cần giữ test?

Chọn Keep khi test còn bảo vệ một hành vi hoặc invariant có hiệu lực và thay đổi không làm mất mục tiêu đó.

Ví dụ:

- Refactor nội bộ nhưng API contract không đổi.
- Thêm một field optional mà hành vi phân quyền vẫn giữ nguyên.
- Tối ưu query nhưng quy tắc lọc và phân trang không đổi.
- Đổi framework UI nhưng quy tắc tính giá không đổi.
- Thêm một loại notification nhưng trạng thái order vẫn có semantics cũ.

### 9.1. Giữ test bảo vệ invariant

Invariant có thể nằm ngoài phần code được sửa:

- Không thể truy cập dữ liệu tenant khác.
- Tổng tiền không âm.
- Mỗi operation ID chỉ tạo một giao dịch.
- Một order chỉ có một payment đang hiệu lực.
- Trạng thái đã hủy không quay lại trạng thái đã xác nhận nếu contract cấm.

Những test này nên tiếp tục chạy khi thay đổi có khả năng tác động invariant, ngay cả khi file test không liên quan trực tiếp.

### 9.2. Giữ test để phát hiện tác động ngoài dự kiến

Regression test có giá trị vì nó kiểm tra hành vi mà nhóm có thể không nghĩ đến khi thay đổi. Không nên bỏ qua test chỉ vì người phát triển tin rằng refactor không đổi behavior. Test hiện có có thể là bằng chứng độc lập cho cam kết đó.

## 10. Khi nào có thể loại bỏ test?

Chọn Remove khi test không còn đại diện cho một yêu cầu hoặc rủi ro đang được hỗ trợ, hoặc khi có bằng chứng một test khác bảo vệ cùng hành vi với chất lượng tương đương hoặc tốt hơn.

Các lý do hợp lệ có thể gồm:

- Tính năng đã bị loại bỏ và không còn được hỗ trợ.
- Quy tắc cũ được thay thế hoàn toàn.
- Test trùng lặp và không thêm dữ liệu, đường đi hoặc oracle mới.
- Test phụ thuộc vào implementation đã bị loại bỏ, trong khi contract được bảo vệ ở tầng phù hợp hơn.
- Một test lớn được tách thành các test nhỏ và toàn bộ mục tiêu cũ đã được bao phủ.
- Test không thể chạy vì môi trường hoặc sản phẩm đã ngừng hỗ trợ, và rủi ro đã được xử lý bằng phương pháp khác.

### 10.1. Không nhầm test trùng với test tương tự

Hai test có cùng tên hoặc input gần giống nhau vẫn có thể bảo vệ các điều kiện khác nhau:

- Một test chạy với user thường, test kia với admin.
- Một test kiểm tra tenant hiện tại, test kia kiểm tra cross-tenant isolation.
- Một test kiểm tra response, test kia kiểm tra side effect.
- Một test kiểm tra trạng thái trước commit, test kia kiểm tra sau commit.

Trước khi loại bỏ, so sánh mục tiêu, precondition, đường đi, oracle, risk và requirement mapping.

### 10.2. Thay thế trước khi xóa

Nếu test cũ cần được thay bằng test mới:

1. Tạo test thay thế.
2. Xác minh test mới bao phủ mục tiêu cũ và các rủi ro cần giữ.
3. Chạy test mới trong môi trường phù hợp.
4. Cập nhật traceability.
5. Sau đó mới loại bỏ test cũ.

Không để khoảng trống bảo vệ trong thời gian chuyển đổi.

### 10.3. Test flaky không tự động là test vô dụng

Test flaky có thể đang bảo vệ một rủi ro thật nhưng cách đồng bộ hoặc fixture chưa ổn định. Trước khi xóa:

- Xác định nguyên nhân flaky.
- Kiểm tra test có bắt lỗi thực tế trước đây không.
- Tách oracle khỏi phần setup mong manh nếu có thể.
- Sửa điều kiện không xác định hoặc chuyển test sang tầng phù hợp.
- Ghi nhận rủi ro nếu phải tạm vô hiệu hóa.

Nếu cần quarantine, phải có owner và thời hạn xem xét. Quarantine kéo dài không được coi là coverage đang hoạt động.

## 11. Phân loại thay đổi và tập test thường cần xem xét

| Loại thay đổi | Test cần xem xét |
|---|---|
| Thêm business rule | Add test cho rule, boundary, negative và state transition |
| Sửa bug | Add regression test; giữ các test liên quan; có thể sửa fixture |
| Refactor nội bộ | Keep contract và behavior tests; chọn test component/integration liên quan |
| API contract | Modify contract tests; Add compatibility và consumer tests |
| Database schema/migration | Add migration, data integrity và rollback/recovery tests |
| Thay đổi quyền | Add/modify positive, negative và cross-tenant tests |
| Thay đổi async/message | Add duplicate, ordering, retry, failure và consumer tests |
| Thay đổi cấu hình | Add profile/configuration tests và kiểm tra môi trường triển khai |
| Dependency/library upgrade | Keep behavior tests; Add compatibility, integration và security checks theo rủi ro |
| Thay đổi hiệu năng | Add workload hoặc benchmark phù hợp; Keep functional invariants |
| Loại bỏ feature | Modify workflow và contract tests; Remove test chỉ bảo vệ feature đã ngừng |

Đây là danh sách định hướng. Cần xem tác động thực tế và requirement thay vì áp dụng máy móc.

## 12. Test Impact Analysis

Test Impact Analysis (TIA) là quá trình chọn tập test có khả năng bị ảnh hưởng bởi thay đổi. Mục tiêu là giảm thời gian phản hồi nhưng vẫn giữ mức bảo vệ phù hợp.

Nguồn dữ liệu có thể gồm:

- Mapping test với file, function hoặc module.
- Code coverage từ lần chạy trước.
- Dependency graph.
- Requirement-to-test traceability.
- Runtime trace và service map.
- Ownership và lịch sử lỗi.
- Risk classification.

### 12.1. TIA dựa trên code coverage

Nếu test A từng chạy qua module X và module X thay đổi, test A có thể được chọn.

Ưu điểm:

- Có thể tự động thu thập.
- Hỗ trợ chọn test theo vùng code.
- Có thể giảm tập test cho thay đổi cục bộ.

Giới hạn:

- Coverage lịch sử có thể không đại diện cho dữ liệu mới.
- Test chạy qua code không chắc assertion đủ mạnh.
- Thay đổi schema, config hoặc dependency ngoài có thể không được phản ánh đầy đủ.
- Dynamic behavior có thể khó ánh xạ.

### 12.2. TIA dựa trên dependency

Chọn test của module thay đổi và các consumer/dependency liên quan. Phương pháp này hữu ích cho service, API, event và database schema.

Giới hạn: graph có thể không đầy đủ hoặc không thể hiện điều kiện runtime. Cần kết hợp review của người hiểu kiến trúc.

### 12.3. TIA dựa trên requirement

Chọn test liên kết với requirement hoặc business rule thay đổi. Cách này giúp nhóm hiểu vì sao test cần chạy và dễ báo cáo coverage theo nghiệp vụ.

Giới hạn: traceability phải được cập nhật liên tục. Mapping cũ có thể bỏ sót test hoặc tạo liên kết sai.

### 12.4. TIA dựa trên rủi ro

Ngay cả khi test không được chọn bởi code diff hoặc coverage, có thể cần chạy nếu thay đổi có thể tác động đến rủi ro nghiêm trọng. Ví dụ thay đổi cách xác thực token có thể cần chạy toàn bộ security regression liên quan.

### 12.5. Tập test an toàn (safe selection)

Một tập test chọn lọc cần được đánh giá về khả năng bỏ sót. Nếu không chắc dependency graph hoặc coverage đã đầy đủ, hãy mở rộng tập test hoặc chạy suite rộng hơn.

Không nên tối ưu tốc độ bằng cách loại test quan trọng chỉ vì công cụ không tìm thấy liên kết.

## 13. Phân tầng test sau khi thay đổi

Tập test được chọn nên bao gồm nhiều tầng theo rủi ro:

| Tầng | Câu hỏi sau thay đổi |
|---|---|
| Unit | Quy tắc hoặc phép tính mới có đúng không? |
| Component/service | Thành phần xử lý input, state và dependency đúng không? |
| API/contract | Schema, status, auth và semantics có đúng không? |
| Integration | Database, queue, cache và provider phối hợp đúng không? |
| End-to-end | Workflow quan trọng vẫn hoàn tất không? |
| Non-functional | Latency, throughput, resource hoặc reliability có bị ảnh hưởng không? |
| Exploratory/manual | Có hành vi bất ngờ, vấn đề UX hoặc ngữ cảnh chưa được mô hình hóa không? |

Không cần chạy mọi tầng cho mọi thay đổi. Nhưng với thay đổi xuyên nhiều thành phần hoặc rủi ro cao, chỉ chạy unit test thường không đủ.

## 14. Ví dụ: thay đổi ngưỡng miễn phí vận chuyển

Giả sử trước đây đơn hàng từ 300.000 VND được miễn phí vận chuyển. Yêu cầu mới tăng ngưỡng lên 400.000 VND.

### 14.1. Mô tả hành vi

Before:

- Tổng hàng từ 300.000 trở lên: phí vận chuyển bằng 0.

After:

- Tổng hàng từ 400.000 trở lên: phí vận chuyển bằng 0.
- Dưới 400.000: áp dụng bảng phí theo khu vực.

Invariant cần giữ:

- Tổng thanh toán bằng tiền hàng trừ giảm giá cộng thuế và phí.
- Không tính phí vận chuyển hai lần.
- Refund dùng đúng thành phần giá đã lưu theo contract.
- API và trang checkout hiển thị cùng một tổng.

### 14.2. Quyết định test

| Test hiện tại hoặc nhu cầu | Hành động | Lý do |
|---|---|---|
| Test đơn 250.000 có phí | Keep hoặc kiểm tra lại expected | Vẫn dưới ngưỡng mới |
| Test đơn 300.000 được miễn phí | Modify | Expected thay đổi theo rule mới |
| Test đơn 400.000 | Add nếu chưa có | Kiểm tra đúng biên mới |
| Test đơn 400.001 | Add nếu chưa có | Kiểm tra phía trên biên |
| Test phí theo khu vực | Keep | Rule khu vực vẫn có hiệu lực dưới ngưỡng |
| Test tổng tiền checkout | Keep và chạy | Bảo vệ invariant tổng tiền |
| Test refund | Keep và đánh giá impact | Cần bảo đảm giá trị đã lưu được dùng đúng |
| Test snapshot UI cũ | Modify nếu nội dung/ngưỡng hiển thị đổi | Cập nhật nội dung có chủ đích |
| Test rule cũ chỉ còn ngưỡng 300.000 | Remove sau khi thay thế | Không còn đại diện cho requirement |

### 14.3. Bộ test biên

| Test ID | Đầu vào | Expected |
|---|---:|---|
| SHIP-001 | 299.999 VND | Có phí theo khu vực |
| SHIP-002 | 300.000 VND | Có phí theo khu vực |
| SHIP-003 | 399.999 VND | Có phí theo khu vực |
| SHIP-004 | 400.000 VND | Miễn phí vận chuyển |
| SHIP-005 | 400.001 VND | Miễn phí vận chuyển |

Expected chi tiết phải tính cả giảm giá, thuế và định nghĩa “tổng hàng” trong contract. Không được tự suy luận ngưỡng dựa trên tổng thanh toán nếu requirement nói về subtotal.

## 15. Ví dụ: thay đổi API response

Giả sử API lấy chi tiết đơn hàng đổi trường customerName từ bắt buộc thành nullable vì đơn cũ có thể thiếu thông tin khách hàng.

### 15.1. Phạm vi ảnh hưởng

- API schema.
- Backend serialization.
- Web client.
- Mobile client.
- Export CSV.
- Notification consumer nếu sử dụng tên khách hàng.
- Báo cáo hoặc tích hợp partner.

### 15.2. Quyết định test

| Test | Hành động | Expected |
|---|---|---|
| Schema test yêu cầu customerName luôn là string | Modify | Cho phép null theo contract mới |
| Test đơn có customerName | Keep | Hành vi cũ vẫn đúng |
| Test đơn không có customerName | Add | Response null hoặc fallback theo contract |
| Test mobile hiển thị null | Add/modify | Không crash và hiển thị fallback đúng |
| Test export CSV | Add nếu consumer bị ảnh hưởng | Không lỗi khi field null |
| Test authorization | Keep | Thay đổi field không làm lộ đơn ngoài quyền |
| Test event payload không liên quan | Keep nếu contract không đổi | Bảo vệ hành vi downstream |

### 15.3. Không làm yếu contract quá mức

Nếu chỉ customerName được phép null, không nên biến toàn bộ object thành optional hoặc cho phép mọi field null. Test schema cần xác minh đúng phạm vi thay đổi.

## 16. Ví dụ: refactor không đổi hành vi

Giả sử nhóm tách một service lớn thành hai module nhưng contract công khai không đổi.

Quyết định thường gặp:

- Keep test API contract.
- Keep test business rule và invariant.
- Chạy unit/component test cho module mới.
- Chạy integration test qua ranh giới module mới.
- Chạy E2E smoke cho workflow cốt lõi.
- Add test nếu refactor tạo một boundary hoặc failure mode mới.
- Không sửa expected result chỉ vì implementation được tổ chức lại.
- Remove test implementation-specific chỉ sau khi xác nhận chúng không bảo vệ contract riêng.

Refactor là cơ hội kiểm tra lại test suite. Tuy nhiên, nếu một test nội bộ đang bảo vệ một invariant quan trọng chưa có test ở tầng cao hơn, không nên xóa chỉ vì tên class hoặc method đã đổi.

## 17. Ví dụ: sửa lỗi retry tạo giao dịch trùng

Giả sử khi payment provider timeout sau khi đã xử lý giao dịch, client retry và hệ thống tạo debit thứ hai.

### 17.1. Regression test bắt buộc

Test cần:

- Tạo payment request với operation ID hoặc idempotency key.
- Mô phỏng provider đã commit nhưng response bị mất.
- Gửi lại cùng thao tác.
- Xác minh chỉ một payment và một debit.
- Xác minh response hoặc trạng thái tra cứu phản ánh kết quả đã commit.

### 17.2. Test liên quan cần giữ hoặc bổ sung

| Test | Hành động | Lý do |
|---|---|---|
| Payment success thông thường | Keep | Bảo vệ đường thành công |
| Provider từ chối trước commit | Keep | Bảo vệ lỗi cuối |
| Timeout trước khi provider nhận request | Keep hoặc modify | Phân biệt trạng thái chưa xử lý |
| Timeout sau provider commit | Add | Tái hiện bug |
| Retry cùng key và payload | Add | Xác minh idempotency |
| Cùng key nhưng payload khác | Add nếu chưa có | Ngăn tái sử dụng key sai |
| Hai request cùng key đồng thời | Add nếu chưa có | Kiểm tra race condition |
| Refund sau payment | Keep và chạy | Bảo vệ workflow downstream |

Không nên chỉ thêm một test mock provider trả timeout chung chung. Cần mô phỏng đúng điểm timeout trước hay sau commit vì expected result khác nhau.

## 18. Thay đổi schema và migration

Thay đổi database schema có thể ảnh hưởng dữ liệu hiện có, ứng dụng đang chạy và consumer khác.

Các câu hỏi:

- Migration có giữ nguyên dữ liệu không?
- Có giá trị mặc định hoặc backfill không?
- Có thể chạy trong khi ứng dụng cũ vẫn hoạt động không?
- Có tương thích với phiên bản trước và sau deploy không?
- Rollback có an toàn không?
- Index hoặc constraint mới có thể thất bại vì dữ liệu trùng không?
- Query plan hoặc storage usage có thay đổi đáng kể không?

### 18.1. Test cần xem xét

- Migration trên database rỗng.
- Migration trên dataset có dữ liệu đại diện.
- Giá trị null và dữ liệu cũ.
- Duplicate business key trước khi thêm unique constraint.
- Backfill và tính đúng của dữ liệu chuyển đổi.
- Ứng dụng cũ đọc schema mới nếu có rolling deployment.
- Ứng dụng mới đọc dữ liệu đã migration.
- Rollback hoặc forward-fix theo chiến lược triển khai.
- Performance của query sau thay đổi index hoặc column.

### 18.2. Không loại bỏ test dữ liệu cũ quá sớm

Test migration cần giữ các fixture đại diện cho dữ liệu lịch sử. Nếu chỉ kiểm tra schema mới trên database rỗng, có thể bỏ sót lỗi backfill hoặc constraint khi dữ liệu thực tế tồn tại.

## 19. Thay đổi feature flag và cấu hình

Feature flag tạo ra nhiều trạng thái cấu hình:

- Flag tắt.
- Flag bật cho tất cả.
- Flag bật theo tenant hoặc nhóm người dùng.
- Flag bật theo tỷ lệ.
- Flag thay đổi trong khi session đang hoạt động.
- Flag không tải được hoặc có giá trị mặc định.

Khi flag thay đổi, test cần xác định:

- Test nào bảo vệ behavior cũ.
- Test nào kiểm tra behavior mới.
- Test nào kiểm tra chuyển trạng thái flag.
- Test nào kiểm tra fallback khi config thiếu hoặc lỗi.
- Test nào kiểm tra hai phiên bản tương thích trong rollout.

Khi feature đã được bật hoàn toàn và code cũ được xóa, có thể loại bỏ test riêng cho nhánh flag cũ sau khi xác nhận không còn deployment hoặc tenant nào phụ thuộc.

## 20. Thay đổi dependency hoặc thư viện

Nâng cấp thư viện có thể thay đổi semantics, hiệu năng, serialization, TLS, retry hoặc cách xử lý exception.

Chọn test dựa trên:

- API của dependency được sử dụng.
- Các wrapper hoặc adapter nội bộ.
- Contract với hệ thống ngoài.
- Cách cấu hình và khởi tạo.
- Các failure mode mới.
- Security advisory hoặc behavior thay đổi.

Ví dụ nâng cấp HTTP client:

- Keep test API contract của service.
- Add/modify test timeout và cancellation.
- Test connection pooling và TLS nếu thuộc phạm vi.
- Test retry không lặp side effect.
- Chạy integration test với mock server hoặc sandbox.
- Chạy performance profile nếu thay đổi connection hoặc serialization behavior.

Không cần chạy tất cả test không liên quan đến dependency nếu impact analysis có căn cứ, nhưng cần giữ regression cho các workflow sử dụng client đó.

## 21. Duy trì traceability khi thay đổi

Traceability nối requirement, risk, component và test. Khi thay đổi, mapping này giúp tìm test cần xem xét và phát hiện requirement chưa có test.

Một đồ thị truy vết có thể là:

~~~text
REQ-SHIP-THRESHOLD-02
       |
       v
BR-SHIP-FREE-DELIVERY
       |
       v
Pricing Service
       |
       +----> TC-SHIP-BOUNDARY-001
       +----> TC-SHIP-BOUNDARY-002
       +----> TC-CHECKOUT-TOTAL-004
       |
       v
Checkout API
       |
       +----> TC-API-ORDER-DETAIL-003
       +----> TC-E2E-CHECKOUT-001
~~~

### 21.1. Traceability hai chiều

Từ requirement có thể tìm test bảo vệ nó. Từ test có thể tìm requirement hoặc risk giải thích vì sao test tồn tại.

Khi requirement bị loại bỏ:

- Tìm các test chỉ bảo vệ requirement đó.
- Kiểm tra test có bảo vệ invariant khác không.
- Xác định test cần sửa hoặc loại bỏ.

Khi test bị loại bỏ:

- Kiểm tra requirement còn được bảo vệ ở đâu.
- Xác minh test thay thế.
- Cập nhật coverage report.

### 21.2. Tránh mapping quá rộng

Gắn một test với toàn bộ module có thể giúp tìm kiếm nhưng không đủ để quyết định Add/Modify/Keep/Remove. Nên gắn test với hành vi, rule hoặc risk cụ thể khi có thể.

## 22. Quản lý bộ regression theo thời gian

Bộ regression là tập test được duy trì để phát hiện lỗi do thay đổi. Nó cần được review thường xuyên vì sản phẩm, kiến trúc và rủi ro thay đổi.

Các nhóm có thể gồm:

- Smoke: xác minh khả năng hoạt động tối thiểu.
- Critical path: workflow nghiệp vụ quan trọng.
- Targeted regression: test liên quan đến change set.
- Full regression: phạm vi rộng hơn theo lịch hoặc trước release.
- Contract regression: API và event compatibility.
- Security regression: quyền, tenant và dữ liệu nhạy cảm.
- Non-functional regression: performance, reliability và resource.

### 22.1. Chạy theo giai đoạn

Ví dụ pipeline:

| Giai đoạn | Tập test | Mục tiêu |
|---|---|---|
| Commit/PR | Unit, static checks và test tác động trực tiếp | Phản hồi nhanh |
| Pre-merge | Component, API và targeted integration | Kiểm tra dependency liên quan |
| Post-merge | Regression rộng hơn | Phát hiện tương tác ngoài phạm vi trực tiếp |
| Nightly | Full regression, soak hoặc workload phù hợp | Kiểm tra độ ổn định và tác động dài hạn |
| Pre-release | Critical path, security, integration và risk-based suite | Bằng chứng cho quyết định phát hành |

Đây là một cấu trúc tham khảo. Tổ chức cần chọn theo thời gian pipeline, mức rủi ro và năng lực môi trường.

### 22.2. Không biến targeted regression thành full regression thu nhỏ tùy tiện

Tập test được chọn cho PR cần dựa trên impact analysis. Nếu chọn quá ít, có thể bỏ sót consumer. Nếu chọn quá nhiều, feedback chậm và nhóm có thể bắt đầu bỏ qua kết quả.

Nên ghi lại lý do chọn test và những vùng chưa được chạy để người review hiểu giới hạn bằng chứng.

## 23. Đánh giá chất lượng quyết định chọn test

Một quy trình change-driven tốt cần theo dõi:

- Tỷ lệ change có impact analysis.
- Tỷ lệ requirement có test liên kết.
- Số test được thêm vì bug regression.
- Tỷ lệ test bị sửa do requirement thay đổi.
- Số test bị loại bỏ có replacement evidence.
- Thời gian chạy targeted suite.
- Tỷ lệ lỗi lọt qua do impact analysis bỏ sót.
- Flaky rate.
- Chi phí bảo trì.
- Tỷ lệ test không còn owner hoặc requirement mapping.

Không nên dùng số lượng test add hoặc remove làm KPI độc lập. Mục tiêu là bảo vệ rủi ro với chi phí phù hợp.

### 23.1. Đo chất lượng lựa chọn

Sau mỗi defect lọt qua, xem lại:

- Thay đổi có được phân tích không?
- Test nào đã chạy?
- Test nào lẽ ra cần chạy?
- Dependency hoặc requirement mapping nào bị thiếu?
- Oracle nào chưa đủ mạnh?
- Có cần thêm test hay sửa quy trình impact analysis?

Không phải mọi lỗi production đều có thể được ngăn bởi một test. Nhưng phân tích sau sự cố giúp cải thiện lựa chọn test dựa trên bằng chứng.

## 24. Mẫu change impact record

Có thể dùng mẫu sau trong pull request hoặc change review:

~~~text
Change ID:
Requirement / Issue:
Mục tiêu thay đổi:
Behavior before:
Behavior after:

Directly changed components:
Indirect dependencies:
Data / schema / event impact:
Security / permission impact:
Operational / performance impact:

Risks:
  - Risk ID:
    Impact:
    Likelihood:
    Mitigation:

Test decisions:
  - Test ID:
    Action: ADD / MODIFY / KEEP / REMOVE
    Reason:
    Expected result:
    Evidence:

Tests selected for this change:
Tests not run and rationale:
Open questions:
Reviewer / owner:
~~~

Mẫu này giúp người review hiểu phạm vi và lý do chọn test mà không cần suy luận từ danh sách file thay đổi.

## 25. Mẫu quyết định cho từng test

| Trường | Nội dung |
|---|---|
| Test ID | Định danh test |
| Requirement ID | Requirement hoặc rule được bảo vệ |
| Risk ID | Rủi ro liên quan |
| Component | Module hoặc service |
| Change relation | Direct, indirect hoặc unaffected |
| Current behavior | Test đang xác minh điều gì |
| Decision | Add, Modify, Keep hoặc Remove |
| Rationale | Lý do quyết định |
| Expected result | Kết quả sau thay đổi |
| Test layer | Unit, API, integration, E2E hoặc manual |
| Evidence | Kết quả, trace, report hoặc replacement test |
| Owner | Người chịu trách nhiệm |

## 26. Các sai lầm thường gặp

- **Chỉ chạy test của file thay đổi:** bỏ sót consumer và dependency gián tiếp.
- **Chạy toàn bộ suite cho mọi thay đổi mà không phân tích:** feedback chậm và khó biết vùng rủi ro.
- **Chỉ dựa trên code coverage:** bỏ sót contract, schema, config và business impact.
- **Sửa expected result để test xanh:** có thể hợp thức hóa regression.
- **Không thêm regression test cho bug:** lỗi có thể quay lại.
- **Xóa test flaky ngay:** bỏ mất một lớp bảo vệ trước khi hiểu nguyên nhân.
- **Giữ test đã lỗi thời:** suite chứa assertion không còn phản ánh sản phẩm.
- **Xóa test trùng dựa trên tên:** hai test có thể bảo vệ invariant khác nhau.
- **Không cập nhật traceability:** requirement và test dần mất liên kết.
- **Không kiểm tra dữ liệu migration:** test trên database rỗng tạo cảm giác an toàn giả.
- **Bỏ qua feature flag:** một nhóm user hoặc tenant có thể chạy behavior khác.
- **Không xem xét side effect:** API chính đúng nhưng event hoặc consumer sai.
- **Không ghi test đã bỏ qua:** người review không biết giới hạn bằng chứng.
- **Đếm số lượng test thay cho rủi ro được bảo vệ:** tạo suite lớn nhưng thiếu giá trị.

## 27. Checklist review thay đổi

| Nhóm | Câu hỏi |
|---|---|
| Requirement | Hành vi before/after đã rõ chưa? |
| Scope | Component, API, data và workflow nào thay đổi? |
| Dependency | Consumer và dependency gián tiếp đã được xem xét chưa? |
| Risk | Hậu quả và khả năng lỗi đã được đánh giá chưa? |
| Add | Có hành vi mới hoặc khoảng trống test nào cần bổ sung không? |
| Modify | Expected result, fixture hoặc contract nào đã đổi có chủ đích? |
| Keep | Invariant nào vẫn phải được bảo vệ? |
| Remove | Có bằng chứng test không còn mục đích hoặc đã được thay thế không? |
| Oracle | Test có kiểm tra đúng hành vi và side effect không? |
| Data | Setup, migration và dữ liệu lịch sử đã được xem xét chưa? |
| Security | Permission và tenant boundary có bị ảnh hưởng không? |
| Integration | API, event, queue và provider có cần test không? |
| Non-functional | Latency, throughput hoặc reliability có thể đổi không? |
| Selection | Tập test được chọn có đủ an toàn không? |
| Skipped tests | Test chưa chạy có lý do và rủi ro được ghi nhận không? |
| Traceability | Requirement, risk, test và change ID có liên kết không? |
| Ownership | Ai review và duy trì test sau thay đổi? |

## 28. Quy trình thực hành

Khi xác định test cần thêm, sửa, giữ lại hoặc loại bỏ:

1. Đọc change request và làm rõ mục tiêu nghiệp vụ.
2. Viết hành vi before/after và các invariant cần giữ.
3. Xác định thành phần thay đổi trực tiếp.
4. Lập dependency map cho API, event, data và consumer liên quan.
5. Đánh giá impact, likelihood, blast radius và độ phức tạp.
6. Tìm test hiện có qua requirement, code coverage, dependency và risk mapping.
7. Đánh giá oracle và phạm vi của từng test được tìm thấy.
8. Phân loại từng test thành Add, Modify, Keep hoặc Remove.
9. Thêm regression cho bug và các nhánh/rủi ro mới chưa được bảo vệ.
10. Cập nhật fixture hoặc expected result chỉ khi requirement thay đổi có căn cứ.
11. Giữ test bảo vệ invariant còn hiệu lực.
12. Chỉ loại bỏ test khi có bằng chứng nó không còn mục tiêu hoặc đã được thay thế.
13. Chọn targeted suite và suite rộng hơn theo mức rủi ro.
14. Ghi rõ test đã chạy, test chưa chạy và lý do.
15. Cập nhật traceability và owner.
16. Sau release, dùng defect và telemetry để cải thiện impact analysis.

Thiết kế kiểm thử theo thay đổi giúp bộ test phát triển cùng sản phẩm. Add bảo vệ hành vi mới và lỗi đã sửa; Modify giữ test đồng bộ với yêu cầu mới; Keep bảo vệ các invariant vẫn có hiệu lực; Remove loại bỏ những kiểm tra đã mất mục đích sau khi có bằng chứng thay thế. Khi quyết định dựa trên impact analysis, rủi ro và traceability, nhóm có thể chọn tập test phù hợp cho từng thay đổi mà vẫn duy trì regression suite đáng tin cậy.
