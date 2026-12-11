# Tổ chức test theo khả năng sản phẩm và ranh giới thành phần

Một bộ kiểm thử (test suite) cần phản ánh được hai điều: sản phẩm cung cấp những khả năng nào cho người dùng và các khả năng đó được thực hiện qua những thành phần nào. Tổ chức test theo **khả năng sản phẩm (product capability)** giúp nhóm nhìn thấy phạm vi hành vi nghiệp vụ cần bảo vệ. Tổ chức test theo **ranh giới thành phần (component boundary)** giúp xác định nơi hành vi được kiểm tra, phụ thuộc nào cần thiết, nhóm nào sở hữu test và lỗi có thể nằm ở đâu.

Hai góc nhìn này bổ sung cho nhau. Nếu chỉ nhóm theo tên thư mục kỹ thuật, người đọc khó biết một luồng nghiệp vụ quan trọng đã được kiểm tra đầy đủ chưa. Nếu chỉ nhóm theo hành trình người dùng, nhóm khó tìm test gần với một thành phần cụ thể để chạy nhanh khi thay đổi code. Một cấu trúc tốt giữ được mối liên kết giữa khả năng sản phẩm, thành phần, test case, lần thực thi và bằng chứng.

## 1. Hiểu hai trục tổ chức

### Khả năng sản phẩm

Khả năng sản phẩm mô tả một giá trị hoặc hành vi mà người dùng, khách hàng hay hệ thống tích hợp có thể thực hiện. Ví dụ trong một nền tảng thương mại điện tử:

- Quản lý tài khoản và quyền truy cập.
- Tìm kiếm và xem sản phẩm.
- Tạo giỏ hàng và đặt hàng.
- Thanh toán và hoàn tiền.
- Theo dõi giao hàng.
- Quản lý thông báo và tùy chọn người dùng.

Một capability có thể đi qua nhiều màn hình, API, dịch vụ và kho dữ liệu. Vì vậy, đây là góc nhìn phù hợp để trả lời: **người dùng có thể làm gì và những quy tắc nghiệp vụ nào cần được bảo vệ?**

Capability nên được mô tả bằng hành vi hoặc kết quả có ý nghĩa với sản phẩm, không chỉ bằng tên màn hình hay tên class. Chẳng hạn, “hoàn tất thanh toán” mô tả tốt hơn “PaymentPage”, vì hành vi này có thể được khởi tạo từ web, ứng dụng di động hoặc API đối tác.

### Ranh giới thành phần

Thành phần (component) là một phần có trách nhiệm tương đối rõ trong kiến trúc, có giao diện hoặc ranh giới tương tác xác định. Tùy hệ thống, thành phần có thể là:

- Module hoặc package trong một ứng dụng nguyên khối.
- Domain service hoặc application service.
- API service, worker hoặc microservice.
- Adapter kết nối với nhà cung cấp bên ngoài.
- Thành phần giao diện hoặc thư viện dùng chung.
- Kho dữ liệu, bộ xử lý sự kiện hoặc hàng đợi.

Ranh giới có thể được xác định bằng public API, interface, event schema, contract, quyền sở hữu dữ liệu hoặc trách nhiệm triển khai. Một thư mục source code chưa chắc là một ranh giới kiến trúc có ý nghĩa; cần xem xét cách các phần tương tác và thay đổi cùng nhau.

Góc nhìn thành phần trả lời: **phần nào chịu trách nhiệm cho hành vi, nó giao tiếp với phần nào và có thể kiểm tra độc lập ở đâu?**

### Kết hợp hai trục

Ví dụ capability “đặt và thanh toán đơn hàng” có thể liên quan đến các thành phần sau:

| Capability | Thành phần | Vai trò trong luồng | Ranh giới có thể kiểm tra |
| --- | --- | --- | --- |
| Đặt hàng và thanh toán | Checkout UI | Thu thập thông tin và hiển thị trạng thái | Component UI và luồng trình duyệt |
| Đặt hàng và thanh toán | Order service | Tạo đơn và quản lý trạng thái đơn hàng | API, domain rule và persistence |
| Đặt hàng và thanh toán | Payment service | Tạo giao dịch và xử lý kết quả thanh toán | API, domain rule và event handler |
| Đặt hàng và thanh toán | Payment gateway adapter | Chuyển đổi request/response với nhà cung cấp | Adapter interface và contract |
| Đặt hàng và thanh toán | Inventory service | Giữ hoặc cập nhật tồn kho | API hoặc event contract |

Một test kiểm tra tính toán tổng tiền có thể nằm gần domain logic của Order service. Một test kiểm tra callback thanh toán trùng có thể nằm ở ranh giới API/event của Payment service. Một test end-to-end xác minh người dùng đặt hàng và nhận trạng thái đã thanh toán sẽ thuộc capability “đặt hàng và thanh toán”, dù nó đi qua nhiều thành phần.

## 2. Chọn trục chính cho cấu trúc test suite

Không có một cây thư mục duy nhất phù hợp với mọi kiến trúc. Chọn trục chính dựa trên cách nhóm tìm test, cách sản phẩm được chia trách nhiệm và mục tiêu của từng bộ kiểm thử.

**Capability làm trục chính** phù hợp khi nhóm thường bắt đầu từ hành vi sản phẩm, cần theo dõi độ bao phủ nghiệp vụ hoặc nhiều thành phần cùng phối hợp để hoàn thành một luồng. Bên trong mỗi capability, có thể chia test theo thành phần hoặc ranh giới kiểm tra.

**Component làm trục chính** phù hợp khi hệ thống là nền tảng gồm nhiều thành phần dùng lại, nhóm sở hữu được phân chia theo service/module và phần lớn thay đổi được kiểm tra tại ranh giới từng thành phần. Trong trường hợp này, cần gắn metadata capability cho test để vẫn truy vấn được mức bao phủ sản phẩm.

Với nhiều sản phẩm, cấu trúc capability-first là điểm khởi đầu dễ hiểu vì nó giúp người đọc bắt đầu từ hành vi cần bảo vệ. Các test dùng chung cho nhiều capability, như xác thực, phân quyền, tương thích API hoặc schema sự kiện, có thể được quản lý trong khu vực shared/contracts và liên kết tới các capability liên quan.

Ví dụ cấu trúc capability-first:

```text
tests/
  capabilities/
    account-access/
      identity-module/
        unit/
        component/
      user-api/
        contract/
        integration/
      journeys/
    order-payment/
      order-service/
        unit/
        component/
      payment-service/
        unit/
        component/
        contract/
      payment-gateway-adapter/
        contract/
        integration/
      journeys/
  shared/
    authorization/
    event-contracts/
    test-data/
  support/
    fixtures/
    factories/
    clients/
```

Đây là ví dụ minh họa, không phải quy định bắt buộc về tên folder. Với một monolith nhỏ, có thể dùng cấu trúc gọn hơn và biểu diễn component bằng tag hoặc metadata. Với hệ thống nhiều repository, mỗi repository có thể giữ test gần code của component, trong khi một manifest hoặc catalog chung ánh xạ test về capability.

Tránh lưu cùng một test ở nhiều thư mục chỉ để phục vụ hai cách tìm kiếm. Một test nên có một vị trí sở hữu chính; các góc nhìn còn lại được tạo bằng tag, catalog, báo cáo hoặc chỉ mục tự động.

## 3. Phân rã capability thành hành vi và quy tắc cần kiểm tra

Trước khi tạo thư mục, cần hiểu capability đủ rõ để xác định test có ý nghĩa. Có thể phân rã theo các câu hỏi sau:

1. Ai hoặc hệ thống nào sử dụng capability này?
2. Điều kiện đầu vào và tiền điều kiện là gì?
3. Luồng thành công chính gồm những bước nào?
4. Những quy tắc nghiệp vụ, giới hạn và chuyển trạng thái nào cần bảo vệ?
5. Các trường hợp lỗi, từ chối, timeout, retry hoặc gửi sự kiện lặp là gì?
6. Capability phụ thuộc vào dữ liệu, dịch vụ hoặc nhà cung cấp nào?
7. Những rủi ro nào có tác động lớn nếu hành vi sai?

Ví dụ capability “đặt hàng và thanh toán” có thể được chia thành các hành vi:

| Hành vi | Quy tắc hoặc rủi ro | Trường hợp kiểm thử tiêu biểu |
| --- | --- | --- |
| Tạo đơn hàng | Đơn chỉ được tạo khi giỏ hàng và địa chỉ hợp lệ | Giỏ hợp lệ, giỏ rỗng, sản phẩm ngừng bán |
| Tính tổng tiền | Giá, thuế, phí và giảm giá được áp dụng đúng | Biên số lượng, mã giảm giá hết hạn, làm tròn tiền |
| Khởi tạo thanh toán | Giao dịch gắn đúng đơn hàng và số tiền | Khởi tạo thành công, gateway từ chối, timeout |
| Xử lý callback | Trạng thái cập nhật đúng và xử lý sự kiện lặp an toàn | Callback thành công, thất bại, trùng event ID, chữ ký sai |
| Hoàn tiền | Số tiền và trạng thái hoàn tiền tuân thủ chính sách | Hoàn toàn phần, hoàn một phần, yêu cầu lặp |

Từ danh sách hành vi này, nhóm mới ánh xạ sang component và chọn mức kiểm thử. Cách làm này giảm nguy cơ một thành phần có nhiều test nhưng các quy tắc sản phẩm quan trọng vẫn chưa được kiểm tra.

## 4. Ánh xạ capability tới component và ranh giới kiểm tra

Mỗi hành vi cần được gắn với thành phần chịu trách nhiệm chính và các ranh giới cần xác minh. Có thể dùng một ma trận đơn giản:

| Hành vi sản phẩm | Thành phần sở hữu | Ranh giới | Mức kiểm thử phù hợp |
| --- | --- | --- | --- |
| Tính tổng đơn hàng | Order domain | Hàm/domain object | Unit |
| Tạo đơn và kiểm tra quyền | Order service | API và application service | Component/API |
| Ghi nhận callback thanh toán | Payment service | API/event handler và kho dữ liệu | Component/integration |
| Tương thích thông điệp thanh toán | Payment service và gateway adapter | Event/API contract | Contract |
| Hoàn tất đặt hàng từ giao diện | Nhiều thành phần | Hành trình người dùng | End-to-end |

Mức kiểm thử mô tả phạm vi và cách cô lập, còn capability/component mô tả nội dung và trách nhiệm. Không nên xem “unit”, “integration” hay “end-to-end” là các capability. Một capability thường cần nhiều mức kiểm thử để cân bằng tốc độ, độ chính xác và khả năng phát hiện lỗi.

Các mức thường gặp:

- **Unit test:** kiểm tra logic nhỏ trong ranh giới của function, class hoặc domain object; phụ thuộc bên ngoài thường được thay bằng test double.
- **Component test:** kiểm tra một module/service qua giao diện công khai của nó, có thể dùng database hoặc broker thử nghiệm tùy mục tiêu.
- **Contract test:** xác minh hai bên thống nhất schema, kiểu dữ liệu, giao thức và ý nghĩa request/response hoặc event.
- **Integration test:** xác minh nhiều thành phần hoặc hạ tầng thực sự phối hợp, ví dụ service với database, queue hoặc adapter.
- **End-to-end test:** xác minh một hành trình có ý nghĩa với người dùng qua nhiều ranh giới thực tế.

Ưu tiên kiểm tra quy tắc tại ranh giới gần nơi quy tắc được sở hữu. Dùng end-to-end để xác nhận các thành phần phối hợp trong một số hành trình trọng yếu, không cần lặp lại mọi tổ hợp dữ liệu ở lớp này. Cách phân bổ cuối cùng phải dựa trên rủi ro và chi phí vận hành của hệ thống.

## 5. Đặt tên, định danh và gắn metadata cho test

Tên test cần nói rõ hành vi được kiểm tra và điều kiện quan trọng. ID ổn định giúp liên kết test case với yêu cầu, defect, lần chạy và báo cáo ngay cả khi file hoặc tên hàm thay đổi.

Một quy ước tên có thể gồm capability, component, mức kiểm thử và tình huống:

```text
<CAPABILITY>-<COMPONENT>-<LEVEL>-<SCENARIO>

Ví dụ:
ORDER-PAYMENT-API-COMPONENT-DUPLICATE-CALLBACK
ORDER-DOMAIN-UNIT-ROUNDING-AT-UPPER-BOUNDARY
ACCOUNT-IDENTITY-CONTRACT-USER-CLAIM-SCHEMA
```

Quy ước trên chỉ là gợi ý. Nên giữ ID ngắn, duy nhất, ổn định và không nhúng thông tin dễ thay đổi như số dòng code hoặc tên nhân viên. Tên mô tả của test nên nêu hành vi cụ thể, chẳng hạn `rejects_duplicate_payment_callback_without_second_charge`.

Metadata giúp lọc test theo nhiều chiều mà không nhân bản file. Ví dụ một manifest có thể chứa:

```yaml
id: ORDER-PAYMENT-COMPONENT-DUPLICATE-CALLBACK
capability: order-payment
component: payment-service
boundary: event-handler
level: component
owner: payments-team
priority: critical
tags:
  - regression
  - idempotency
dependencies:
  - payment-test-database
data_profile: isolated-order
timeout_seconds: 30
```

Các trường cần được chuẩn hóa và chỉ duy trì khi có giá trị sử dụng. Ví dụ `owner` có thể là nhóm thay vì cá nhân; `priority` nên theo một bộ mức đã thống nhất; `dependencies` phải phản ánh phụ thuộc thật. Không nên gắn quá nhiều tag tự do khiến cùng một ý nghĩa có nhiều cách viết.

Một test có thể thuộc nhiều capability nếu nó bảo vệ một quy tắc dùng chung. Trong trường hợp này, xác định capability chính và khai báo các liên kết phụ trong metadata hoặc catalog. Không sao chép test để gán nó vào nhiều nơi.

## 6. Quản lý test dùng chung và phụ thuộc giữa các component

Các capability thường dùng chung xác thực, phân quyền, định dạng tiền tệ, event envelope, logging hoặc cơ chế retry. Test của các quy tắc dùng chung nên có vị trí sở hữu rõ ràng, ví dụ trong shared component hoặc contract suite. Capability liên quan tham chiếu tới test đó để báo cáo độ bao phủ.

Phân biệt ba loại dùng chung:

- **Test dùng chung cho một component:** kiểm tra hợp đồng hoặc hành vi mà nhiều capability cùng gọi. Component sở hữu test và chịu trách nhiệm thay đổi.
- **Test tích hợp giữa các component:** kiểm tra một quan hệ cụ thể, ví dụ Order service phát event và Inventory service nhận event. Có thể đặt tại suite integration của capability hoặc khu vực integration có khai báo hai bên sở hữu.
- **Test hành trình xuyên suốt:** kiểm tra kết quả người dùng nhận được khi nhiều component phối hợp. Capability sở hữu hành trình và điều phối các phụ thuộc cần thiết.

Không nên tạo một thư mục “misc” hoặc “common” để chứa mọi test khó phân loại. Khi test được dùng lại, hãy xác định quy tắc nào được bảo vệ, component nào sở hữu nó và nhóm nào chịu trách nhiệm bảo trì.

Đồ thị phụ thuộc cũng cần được thể hiện. Nếu Checkout phụ thuộc Catalog, Pricing, Order và Payment, thay đổi ở Pricing có thể ảnh hưởng nhiều capability. Catalog test hoặc dependency manifest có thể giúp xác định suite liên quan. Nếu không thể xác định phạm vi ảnh hưởng một cách đáng tin cậy, mở rộng phạm vi chạy thay vì bỏ qua test có thể bị tác động.

## 7. Thiết kế fixture và dữ liệu theo capability, component

Dữ liệu cần phù hợp với hành vi sản phẩm và trạng thái mà component sở hữu. Factory hoặc fixture theo capability giúp tạo dữ liệu có ý nghĩa nghiệp vụ, ví dụ một giỏ hàng có hai sản phẩm, một đơn hàng đang chờ thanh toán hoặc một tài khoản có vai trò quản trị.

Ở cấp component, fixture nên cung cấp dữ liệu tối thiểu để kiểm tra ranh giới của component. Một test cho Payment service không nên cần dựng toàn bộ hành trình giao diện nếu mục tiêu chỉ là xử lý callback. Ngược lại, end-to-end test cần dữ liệu nhất quán giữa các component để hành trình thực tế có thể hoàn tất.

Các nguyên tắc quan trọng:

- Tạo dữ liệu riêng cho từng test hoặc worker để chạy song song không ghi đè lẫn nhau.
- Dùng factory có tên theo ý nghĩa nghiệp vụ, ví dụ `create_pending_order()` thay vì một fixture chung với nhiều tham số khó hiểu.
- Giữ tiền điều kiện và dữ liệu đầu vào rõ ràng trong test; tránh ẩn quy tắc quan trọng trong fixture quá phức tạp.
- Có cơ chế cleanup hoặc reset và xác minh cleanup đã hoàn tất khi test có tác động ghi dữ liệu.
- Dùng dữ liệu giả lập hoặc sandbox cho nhà cung cấp bên ngoài; ghi rõ giới hạn của môi trường giả lập.
- Không lưu bí mật, token thật hoặc dữ liệu cá nhân thật trong fixture và artifact kiểm thử.

Ví dụ, test callback thanh toán trùng nên tạo một đơn hàng và một event ID xác định cho test đó. Khi test chạy lại, cần tạo ID riêng cho attempt hoặc truy vấn trạng thái theo correlation ID để không nhầm dữ liệu cũ với dữ liệu mới.

## 8. Chọn và thực thi suite trong CI/CD

Một cấu trúc tốt giúp nhóm chọn đúng test cho từng loại thay đổi. Có thể chia lịch chạy theo mục tiêu:

| Thời điểm | Phạm vi gợi ý | Mục tiêu |
| --- | --- | --- |
| Khi phát triển hoặc tạo pull request | Unit và component test của component thay đổi; contract liên quan | Phản hồi nhanh về logic và giao diện thành phần |
| Trước khi tích hợp | Suite capability bị ảnh hưởng và integration test phụ thuộc | Xác minh hành vi sản phẩm khi các thành phần phối hợp |
| Theo lịch hoặc ban đêm | Regression rộng, nhiều biến thể dữ liệu, end-to-end trọng yếu | Phát hiện lỗi tích lũy và thay đổi tương tác |
| Trước phát hành | Bộ test theo rủi ro phát hành, smoke và hành trình trọng yếu | Xác nhận phạm vi bắt buộc và bằng chứng phát hành |

Đây là cách phân bổ tham khảo. Dự án cần điều chỉnh theo thời gian chạy, tần suất thay đổi, rủi ro và độ ổn định của môi trường. Test critical có thể cần chạy sớm ở nhiều pipeline; test tốn thời gian có thể chạy theo lịch nhưng vẫn phải có cơ chế phát hiện khi thay đổi ảnh hưởng tới nó.

Nên dùng metadata hoặc manifest để tạo tập test thay vì dựa hoàn toàn vào chuỗi tên folder. Ví dụ pipeline có thể chọn:

```text
component = payment-service
AND level IN (unit, component, contract)
```

Hoặc chọn tất cả test có `capability = order-payment` và `priority = critical`. Cú pháp thực tế tùy framework; điều quan trọng là bộ lọc phải được quản lý, có thể xem lại và tạo ra danh sách test cụ thể trong log của lần chạy.

Khi dùng test impact analysis, hệ thống cần ánh xạ file hoặc component thay đổi tới capability và test liên quan. Định kỳ chạy suite rộng để kiểm chứng bộ lọc không bỏ sót quan hệ phụ thuộc. Nếu metadata hoặc dependency graph không đầy đủ, chạy thêm phạm vi dự phòng.

## 9. Thu thập bằng chứng và phân tích lỗi theo cấu trúc suite

Kết quả thực thi cần liên kết với test ID, capability, component, build, môi trường, dữ liệu và run ID. Nhờ vậy, người vận hành có thể xem cùng một lỗi theo góc nhìn sản phẩm hoặc thành phần.

Ví dụ một test trong capability “đặt hàng và thanh toán” thất bại tại ranh giới event handler của Payment service. Báo cáo nên chỉ ra:

- Capability: `order-payment`.
- Component: `payment-service`.
- Boundary: `event-handler`.
- Test ID và mức kiểm thử.
- Build/commit, môi trường, run ID và attempt.
- Dữ liệu hoặc correlation ID dùng để tái hiện.
- Kết quả mong đợi, thực tế, log và trace liên quan.

Khi phân tích thất bại, phân loại nguyên nhân theo bằng chứng:

- **Defect sản phẩm:** logic của component hoặc tương tác giữa các component vi phạm quy tắc.
- **Defect test:** test sai kỳ vọng, fixture không phù hợp hoặc assertion không kiểm tra đúng hành vi.
- **Lỗi môi trường/phụ thuộc:** database, broker, gateway sandbox hoặc worker không sẵn sàng.
- **Flaky test:** cùng điều kiện nhưng kết quả thay đổi do timing, dữ liệu chia sẻ, thứ tự hoặc phụ thuộc không ổn định.

Không suy ra component gây lỗi chỉ từ folder chứa test. Một end-to-end test thuộc capability có thể thất bại vì bất kỳ thành phần nào trong luồng. Cần dùng log, trace, contract và bằng chứng ở từng ranh giới để khoanh vùng.

## 10. Bảo trì suite khi sản phẩm và kiến trúc thay đổi

Khi capability mới xuất hiện, cần bổ sung hành vi, quy tắc, component liên quan và tiêu chí kiểm thử. Khi component được tách, gộp hoặc thay thế, cần cập nhật metadata, dependency graph, owner và nơi thực thi test. Cấu trúc suite phải theo kịp kiến trúc thực tế, nếu không việc chọn test và đọc báo cáo sẽ ngày càng sai lệch.

Flaky test cần được quản lý theo capability và component để nhóm biết nó ảnh hưởng tới hành trình nào và nằm gần ranh giới nào. Lưu lịch sử attempt, log, trace và môi trường. Có thể retry có giới hạn để hỗ trợ chẩn đoán, nhưng phải giữ kết quả thất bại ban đầu và theo dõi test cần sửa. Không dùng retry để che một lỗi không ổn định kéo dài.

Một số hoạt động bảo trì định kỳ:

- Rà soát test không còn gắn với capability hoặc component hiện tại.
- Xóa test trùng lặp sau khi xác minh phạm vi đã được bảo vệ ở nơi khác.
- Cập nhật contract và fixture khi schema hoặc API thay đổi.
- Theo dõi thời gian chạy, tỷ lệ flaky, tỷ lệ test bị bỏ qua và chi phí bảo trì.
- Xác định owner cho suite, shared fixture và integration environment.
- Kiểm tra định kỳ bộ lọc CI và dependency mapping bằng các lần chạy regression rộng.
- Lưu artifact theo chính sách để kết quả có thể truy vết và tái lập.

## 11. Ví dụ hoàn chỉnh: tổ chức suite cho capability thanh toán

Giả sử sản phẩm hỗ trợ khách hàng đặt hàng, thanh toán qua nhà cung cấp bên ngoài và nhận callback để cập nhật trạng thái đơn. Nhóm bắt đầu từ capability `order-payment`, sau đó xác định các component và test cần có.

| Capability/hành vi | Component và ranh giới | Test chính | Bằng chứng quan trọng |
| --- | --- | --- | --- |
| Tính tổng đơn | Order domain / domain rule | Unit test giá, thuế, giảm giá và làm tròn | Input, expected total và assertion |
| Tạo đơn | Order service / API | Component test quyền truy cập, dữ liệu và trạng thái | Request/response, order ID và database state |
| Tạo giao dịch | Payment service / API | Component test số tiền, currency và liên kết đơn | Payment ID, order ID và trạng thái giao dịch |
| Gửi yêu cầu gateway | Gateway adapter / contract | Contract test schema và mapping | Request/response đã chuẩn hóa |
| Nhận callback | Payment service / event handler | Integration test callback thành công, lỗi và trùng | Event ID, log, trace và số giao dịch |
| Hoàn tất thanh toán | Nhiều component / user journey | End-to-end test đặt hàng và hiển thị trạng thái đã thanh toán | Run ID, order ID, payment ID và ảnh chụp trạng thái |

Trong pull request thay đổi Payment service, pipeline chạy unit/component/contract test của Payment service và test capability có liên quan theo dependency mapping. Khi thay đổi luồng đặt hàng, pipeline mở rộng sang Order service, Payment service và hành trình thanh toán. Trước phát hành, nhóm chạy bộ regression theo rủi ro, gồm callback lặp, gateway timeout và hành trình thanh toán trọng yếu.

Nếu test callback lặp thất bại, nhóm có thể đi từ báo cáo capability `order-payment` tới test ID, rồi xem component `payment-service`, boundary `event-handler`, correlation ID và log. Nếu lỗi chỉ xuất hiện trong môi trường tích hợp, nhóm tiếp tục kiểm tra broker, database và cấu hình gateway sandbox. Cấu trúc này hỗ trợ cả việc hiểu tác động sản phẩm và khoanh vùng kỹ thuật.

## 12. Các lỗi tổ chức thường gặp

| Cách tổ chức chưa tốt | Vấn đề phát sinh | Cách cải thiện |
| --- | --- | --- |
| Chỉ chia theo loại test như unit/integration/e2e | Khó nhìn thấy capability nào đã được bảo vệ | Gắn capability và component metadata cho từng test |
| Chỉ chia theo component | Khó theo dõi một hành trình xuyên nhiều service | Tạo catalog capability và liên kết test theo hành vi |
| Sao chép một test vào nhiều folder | Dễ lệch phiên bản và báo cáo đếm trùng | Một vị trí sở hữu, nhiều chỉ mục/tag |
| Đưa mọi test dùng chung vào thư mục misc | Không rõ owner và phạm vi | Xác định shared component, contract hoặc capability chính |
| Dùng tên folder làm bộ lọc CI duy nhất | Thay đổi cấu trúc folder làm thay đổi phạm vi chạy ngoài ý muốn | Dùng ID và metadata ổn định, log danh sách test được chọn |
| Một test end-to-end kiểm tra quá nhiều quy tắc chi tiết | Chạy chậm và khó xác định nguyên nhân lỗi | Kiểm tra quy tắc gần component sở hữu, giữ E2E cho hành trình quan trọng |
| Fixture toàn cục dùng chung giữa các test | Lỗi phụ thuộc thứ tự và dữ liệu cạnh tranh | Dùng factory, namespace và cleanup độc lập |
| Không cập nhật suite khi component được tách hoặc gộp | Test nằm sai nơi, owner và dependency mapping lỗi thời | Rà soát metadata trong thay đổi kiến trúc |

## 13. Quy trình xây dựng hoặc tái cấu trúc test suite

Khi bắt đầu tổ chức mới hoặc cải thiện một bộ test hiện có, có thể thực hiện theo trình tự:

1. **Lập danh mục capability:** thu thập các hành vi sản phẩm, hành trình chính, quy tắc nghiệp vụ và rủi ro.
2. **Lập danh mục component:** xác định trách nhiệm, giao diện, dữ liệu sở hữu, dependency và nhóm phụ trách.
3. **Tạo ma trận ánh xạ:** liên kết capability, hành vi, component, ranh giới và test hiện có.
4. **Xác định lỗ hổng và trùng lặp:** tìm hành vi chưa được kiểm tra, test lặp lại, test không rõ mục đích hoặc không còn phù hợp.
5. **Chọn cấu trúc sở hữu:** chọn capability-first hoặc component-first; quy định vị trí của contract, shared và end-to-end test.
6. **Chuẩn hóa ID và metadata:** xác định capability, component, level, owner, priority, dependency và tag cần dùng.
7. **Cập nhật dữ liệu và fixture:** bảo đảm test độc lập, có thể chạy song song và có cleanup.
8. **Kết nối CI/CD:** tạo bộ lọc theo thay đổi, capability, component và mức rủi ro; lưu danh sách test thực tế đã chạy.
9. **Đánh giá sau triển khai:** so sánh thời gian phản hồi, độ bao phủ, flaky rate và khả năng truy vết trước/sau khi thay đổi.

Các chỉ số hữu ích gồm tỷ lệ hành vi quan trọng có test liên kết, số component có owner rõ ràng, thời gian chạy theo suite, tỷ lệ flaky, tỷ lệ test không chạy và thời gian trung bình để khoanh vùng lỗi. Không nên tối ưu một chỉ số riêng lẻ: giảm thời gian pipeline bằng cách bỏ test quan trọng có thể làm tăng rủi ro sản phẩm.

Một test suite được tổ chức tốt giúp trả lời nhanh ba câu hỏi: **sản phẩm đang bảo vệ capability nào, thay đổi tác động tới component và ranh giới nào, và bằng chứng nào chứng minh các hành vi đó đã được kiểm tra?** Khi capability, component, test ID, metadata và kết quả thực thi được liên kết, nhóm có thể chọn test phù hợp, phân tích thất bại, quản lý regression và duy trì bộ kiểm thử ổn định trong CI/CD.
