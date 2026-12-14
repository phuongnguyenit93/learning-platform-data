# Checklist và câu hỏi định hướng theo vùng rủi ro

> **Chương: Tư duy thiết kế ca** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> Khi thiết kế test, câu hỏi hữu ích không phải là “còn bao nhiêu trường hợp để viết?” mà là “điều gì có thể sai, hậu quả ra sao và bằng chứng nào giúp phát hiện điều đó?”. Checklist theo vùng rủi ro giúp tester, developer và nghiệp vụ rà soát có hệ thống các điểm dễ phát sinh defect: yêu cầu, dữ liệu, quy tắc, trạng thái, quyền, tích hợp, thời gian, giao diện, hiệu năng và môi trường. Checklist không thay thế phân tích theo bối cảnh; nó là bộ câu hỏi gợi mở để không bỏ sót giả định quan trọng và để ưu tiên test theo mức rủi ro.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích cách dùng checklist theo vùng rủi ro để mở rộng tư duy thiết kế test.
2. Phân biệt checklist định hướng với test case, test basis, test oracle và test execution checklist.
3. Đặt câu hỏi có ích theo từng vùng: yêu cầu, dữ liệu, logic, trạng thái, phân quyền, tích hợp, thời gian, giao diện, hiệu năng, bảo mật và vận hành.
4. Chuyển một câu hỏi rủi ro thành claim, test condition, test case và expected result có thể quan sát.
5. Ưu tiên câu hỏi theo khả năng xảy ra, mức độ tác động, khả năng phát hiện và phạm vi ảnh hưởng.
6. Tránh áp dụng checklist máy móc, tạo test trùng lặp hoặc coi việc đánh dấu đủ mục là bằng chứng chất lượng.
7. Sử dụng checklist trong refinement, test design review, exploratory testing và đánh giá trước phát hành.

## 2. Checklist theo vùng rủi ro là gì?

**Checklist theo vùng rủi ro** là tập hợp các câu hỏi định hướng được nhóm theo những khía cạnh có thể làm sản phẩm sai, không an toàn, khó sử dụng hoặc khó vận hành. Nó giúp người thiết kế test:

- Nhận diện giả định chưa được làm rõ.
- Nhìn vấn đề từ nhiều góc độ thay vì chỉ kiểm tra luồng thành công.
- Tìm các tình huống biên, ngoại lệ và tác động phụ.
- Xác định nơi cần bằng chứng ở cấp unit, integration, system hoặc acceptance.
- Trao đổi với nghiệp vụ, developer, vận hành và người dùng đại diện bằng câu hỏi cụ thể.

Checklist là **công cụ gợi mở và rà soát**, không phải danh sách test case hoàn chỉnh. Một câu hỏi như “điều gì xảy ra khi request được gửi hai lần?” cần được phân tích theo yêu cầu, dữ liệu, trạng thái và oracle trước khi chuyển thành test case.

### 2.1. Phân biệt các loại checklist

| Loại | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Risk-area checklist** | Những vùng nào có thể chứa rủi ro cần xem xét? | Quyền, dữ liệu, tích hợp, trạng thái, hiệu năng |
| **Test design checklist** | Đã xem xét đủ điều kiện và kỹ thuật thiết kế chưa? | Biên, lớp tương đương, negative cases, state transition |
| **Test execution checklist** | Trước/khi/sau khi chạy cần kiểm tra gì? | Build, môi trường, dữ liệu, log, cleanup |
| **Release checklist** | Bằng chứng và điều kiện nào cần có trước bàn giao? | Defect, coverage theo rủi ro, security, readiness |
| **Test case** | Với tiền điều kiện và dữ liệu cụ thể, thực hiện bước nào và expected result là gì? | TC-LOGIN-04: tài khoản khóa không được cấp phiên |

Các checklist có thể liên kết với nhau. Ví dụ, câu hỏi “người dùng không có quyền có xem được dữ liệu không?” thuộc risk-area checklist; sau đó được chuyển thành test condition và một hoặc nhiều test case; khi chạy, execution checklist giúp xác minh tài khoản, role và dữ liệu đã sẵn sàng.

### 2.2. Không dùng checklist như công thức bao phủ tuyệt đối

Đánh dấu tất cả mục trong checklist không chứng minh đã kiểm thử đầy đủ. Một mục có thể không liên quan đến sản phẩm; một rủi ro đặc thù có thể không xuất hiện trong checklist chung; một test được viết nhưng không có oracle đúng vẫn không tạo bằng chứng đáng tin.

Hãy ghi rõ:

- Mục nào áp dụng và vì sao.
- Mục nào không áp dụng và lý do.
- Mục nào cần làm rõ thêm.
- Rủi ro nào được kiểm tra, bằng test nào và ở cấp độ nào.
- Rủi ro nào chưa có bằng chứng và ai quyết định chấp nhận.

## 3. Quy trình dùng checklist để thiết kế test

Một quy trình đơn giản gồm sáu bước:

1. **Hiểu mục tiêu:** tính năng phục vụ ai, giải quyết việc gì và kết quả nào có ý nghĩa?
2. **Xác định ranh giới:** thành phần, API, dữ liệu, vai trò, dependency và môi trường nào liên quan?
3. **Rà soát vùng rủi ro:** dùng các nhóm câu hỏi bên dưới để tìm giả định, ngoại lệ và điểm có thể hỏng.
4. **Ưu tiên:** đánh giá khả năng xảy ra, tác động và mức khó phát hiện.
5. **Chuyển thành test:** viết điều kiện, dữ liệu, hành động, oracle, expected result và điểm quan sát.
6. **Review và cập nhật:** thảo luận với người phù hợp; khi yêu cầu hoặc kiến trúc đổi, cập nhật câu hỏi và test liên quan.

```mermaid
flowchart TD
    A["Mục tiêu / yêu cầu"] --> B["Xác định ranh giới và bối cảnh"]
    B --> C["Rà soát checklist theo vùng rủi ro"]
    C --> D["Ghi claim, giả định và câu hỏi mở"]
    D --> E["Ưu tiên theo mức rủi ro"]
    E --> F["Thiết kế test condition / test case / oracle"]
    F --> G["Review và thực thi"]
    G --> H["Đánh giá bằng chứng và rủi ro còn lại"]
    H --> I["Cập nhật checklist, test và quyết định"]
```

## 4. Vùng rủi ro 1 — Yêu cầu, quy tắc và tiêu chí chấp nhận

Yêu cầu mơ hồ hoặc mâu thuẫn có thể làm test và implementation cùng hiểu sai. Trước khi thiết kế test, hãy xác định điều gì đã được quyết định và điều gì còn là giả định.

### Câu hỏi định hướng

- Mục tiêu người dùng hoặc nghiệp vụ cần đạt là gì?
- Ai là người dùng, vai trò hoặc hệ thống gọi chức năng?
- Điều kiện đầu vào, tiền điều kiện và hậu điều kiện là gì?
- Thuật ngữ như “nhanh”, “hợp lệ”, “đủ”, “tốt nhất”, “thành công” có định nghĩa đo được không?
- Có ngoại lệ, chính sách ưu tiên hoặc quy tắc theo loại khách hàng/khu vực không?
- Yêu cầu có mâu thuẫn với contract, quy định hoặc hành vi khác không?
- Ai có thẩm quyền quyết định khi các bên hiểu khác nhau?
- Có tiêu chí chấp nhận và nguồn oracle được phê duyệt chưa?
- Yêu cầu có ID, phiên bản, ngày hiệu lực và liên kết tới test không?

### Ví dụ

Yêu cầu “đơn lớn được miễn phí giao hàng” chưa đủ rõ. Cần hỏi:

- “Đơn lớn” được tính theo tổng trước hay sau giảm giá?
- Ngưỡng bao nhiêu, có bao gồm giá trị đúng bằng ngưỡng không?
- Áp dụng cho mọi khu vực và phương thức giao hàng không?
- Có loại sản phẩm hoặc chương trình nào bị loại trừ?

Chỉ sau khi có câu trả lời được phê duyệt, nhóm mới có thể tạo expected result đáng tin cậy. Không tự đặt ngưỡng theo kinh nghiệm cá nhân.

## 5. Vùng rủi ro 2 — Dữ liệu đầu vào và giá trị biên

Dữ liệu không chỉ là vài giá trị mẫu. Nó có thể kích hoạt nhánh logic, làm thay đổi trạng thái, gây lỗi bảo mật hoặc làm lộ vấn đề về giới hạn.

### Câu hỏi định hướng

- Giá trị nhỏ nhất/lớn nhất được hỗ trợ là bao nhiêu?
- Giá trị ngay dưới, đúng bằng và ngay trên ngưỡng có được kiểm tra?
- Dữ liệu rỗng, null, thiếu trường, sai kiểu hoặc sai định dạng được xử lý thế nào?
- Có dữ liệu trùng, không duy nhất hoặc thứ tự bất thường không?
- Có Unicode, dấu tiếng Việt, emoji, khoảng trắng, ký tự đặc biệt hoặc dữ liệu rất dài không?
- Đơn vị, độ chính xác, làm tròn và chuyển đổi tiền tệ được xác định ra sao?
- Dữ liệu có thể thay đổi giữa lúc đọc và lúc ghi không?
- Dữ liệu lịch sử có tương thích với schema hoặc quy tắc mới không?
- Có dữ liệu nhạy cảm cần ẩn danh, giả lập hoặc giới hạn quyền truy cập không?
- Dữ liệu test có thể tái tạo và dọn sạch an toàn không?

### Cách chuyển câu hỏi thành test

Với ngưỡng miễn phí giao hàng 500.000 VND sau giảm giá:

| Test condition | Dữ liệu | Expected result theo chính sách giả định |
| --- | ---: | --- |
| Dưới ngưỡng | 499.999 | Có phí giao hàng |
| Đúng ngưỡng | 500.000 | Miễn phí giao hàng |
| Trên ngưỡng | 500.001 | Miễn phí giao hàng |
| Tổng âm hoặc dữ liệu sai | -1 hoặc chuỗi không phải số | Từ chối theo contract; không tạo đơn hợp lệ |

Các giá trị và expected result phải khớp chính sách thật. Với tiền tệ, cần xác định đơn vị lưu trữ, thuế, thứ tự giảm giá và quy tắc làm tròn.

## 6. Vùng rủi ro 3 — Logic, điều kiện và phép tính

Lỗi logic có thể xuất hiện ở điều kiện, toán tử, thứ tự xử lý, phép tính, nhánh mặc định hoặc kết hợp nhiều quy tắc.

### Câu hỏi định hướng

- Có điều kiện nào bị bỏ sót hoặc đảo ngược không?
- Các nhánh điều kiện, switch hoặc quy tắc ưu tiên có được kiểm tra?
- Hai điều kiện cùng đúng thì quy tắc nào ưu tiên?
- Điều kiện biên dùng phép lớn hơn hay lớn hơn hoặc bằng, phép AND hay OR?
- Phép tính có overflow, underflow, chia cho 0 hoặc sai độ chính xác không?
- Thứ tự áp dụng giảm giá, thuế, phí và giới hạn có ảnh hưởng kết quả không?
- Giá trị mặc định được chọn dựa trên căn cứ nào?
- Có quy tắc nào phụ thuộc trạng thái hoặc thời gian không?
- Một thay đổi có thể làm sai logic ở khu vực khác không?

### Ví dụ

Quy tắc: thành viên được mượn sách khi tài khoản không bị khóa và số lượt mượn hiện tại nhỏ hơn giới hạn.

```python
def can_borrow(active_loans: int, loan_limit: int, blocked: bool) -> bool:
    return not blocked and active_loans < loan_limit
```

Các câu hỏi giúp mở rộng test:

- Tài khoản bị khóa nhưng còn 0 lượt mượn có được mượn không?
- Số lượt hiện tại đúng bằng giới hạn?
- Số lượt lớn hơn giới hạn do dữ liệu cũ?
- Giới hạn bằng 0?
- Dữ liệu số lượt âm có thể xuất hiện không?
- Quy tắc có thay đổi theo loại thành viên không?

Ví dụ test:

```python
import pytest


@pytest.mark.parametrize(
    ("active_loans", "loan_limit", "blocked", "expected"),
    [
        (0, 3, False, True),
        (2, 3, False, True),
        (3, 3, False, False),
        (4, 3, False, False),
        (0, 3, True, False),
    ],
)
def test_borrow_eligibility(active_loans, loan_limit, blocked, expected):
    assert can_borrow(active_loans, loan_limit, blocked) is expected
```

Đây là ví dụ cho logic đơn giản. Nếu chính sách không định nghĩa cách xử lý dữ liệu âm hoặc giới hạn bằng 0, cần làm rõ trước khi khẳng định expected result.

## 7. Vùng rủi ro 4 — Trạng thái và luồng nghiệp vụ

Các lỗi trạng thái thường xuất hiện khi thao tác sai thứ tự, chuyển trạng thái bị cấm, xử lý lặp hoặc bỏ qua một bước bắt buộc.

### Câu hỏi định hướng

- Những trạng thái hợp lệ của đối tượng là gì?
- Từ trạng thái nào có thể chuyển sang trạng thái nào?
- Có chuyển trạng thái nào bị cấm?
- Điều kiện nào phải đạt trước khi chuyển?
- Nếu một bước giữa chừng thất bại, trạng thái có rollback hoặc bù trừ không?
- Request lặp có tạo tác động lặp không?
- Người dùng có thể thao tác đồng thời trên cùng đối tượng không?
- Trạng thái hiển thị có đồng bộ với trạng thái lưu không?
- Có trạng thái trung gian như PENDING, PROCESSING hoặc UNKNOWN không?
- Khi timeout, hệ thống biết thao tác đã thành công hay chưa bằng cách nào?

### Ví dụ: trạng thái đơn hàng

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: xác nhận đơn
    PENDING_PAYMENT --> PAID: thanh toán hợp lệ
    PENDING_PAYMENT --> CANCELLED: hủy theo chính sách
    PAID --> FULFILLING: bắt đầu xử lý
    FULFILLING --> SHIPPED: bàn giao vận chuyển
```

Checklist có thể dẫn tới test:

- Không cho chuyển DRAFT trực tiếp sang SHIPPED nếu quy trình không cho phép.
- Callback thanh toán lặp không tạo thêm giao dịch logic.
- Timeout không tự kết luận thanh toán thất bại nếu trạng thái chưa rõ.
- Đơn đã PAID không được chuyển về PENDING_PAYMENT nếu không có quy tắc.
- Hủy đơn phải xử lý reservation và hoàn tiền theo chính sách.

## 8. Vùng rủi ro 5 — Phân quyền, bảo mật và quyền riêng tư

Một luồng có thể hoạt động đúng với người dùng hợp lệ nhưng vẫn có defect nghiêm trọng nếu người không có quyền truy cập được dữ liệu hoặc thao tác.

### Câu hỏi định hướng

- Ai được xem, tạo, sửa, xóa hoặc phê duyệt dữ liệu?
- Quyền phụ thuộc vai trò, chủ sở hữu, tenant, tổ chức hay thuộc tính đối tượng?
- Người dùng có thể truy cập dữ liệu của người khác bằng cách thay ID không?
- API có kiểm tra quyền ở phía server hay chỉ ẩn nút trên UI?
- Token hết hạn, sai chữ ký, bị thu hồi hoặc thiếu scope được xử lý thế nào?
- Dữ liệu nhạy cảm có xuất hiện trong response, log, URL hoặc thông báo không?
- Có thể bypass validation bằng gọi API trực tiếp không?
- Thao tác quan trọng có audit log và dấu vết người thực hiện không?
- Rate limit, brute force hoặc lạm dụng chức năng có được kiểm soát?
- Dữ liệu được lưu, truyền và xóa theo chính sách nào?

### Ví dụ

Người dùng A không có quyền xem đơn của người dùng B. Test không nên chỉ xác minh UI không hiển thị liên kết. Cần thử truy cập API bằng ID của B, xác minh response không lộ dữ liệu và không thay đổi trạng thái. Nếu có nhiều tenant, cần kiểm tra ranh giới tenant ở cả API và truy vấn dữ liệu.

Các kiểm thử bảo mật chuyên sâu cần theo chính sách và quy trình được phép của tổ chức. Checklist này giúp nhận diện câu hỏi, không thay thế đánh giá bảo mật chuyên môn.

## 9. Vùng rủi ro 6 — Tích hợp, contract và phụ thuộc

Lỗi có thể xuất hiện ở ranh giới dù từng component chạy đúng khi kiểm tra riêng.

### Câu hỏi định hướng

- Component gửi đúng trường, kiểu dữ liệu, đơn vị và định danh không?
- Contract/API/event schema có cùng phiên bản không?
- Mã trạng thái và cấu trúc lỗi được xử lý đúng không?
- Timeout, retry, circuit breaker và fallback có theo chính sách không?
- Event có thể bị gửi lặp, đến trễ hoặc sai thứ tự không?
- Hệ thống xử lý dependency không sẵn sàng thế nào?
- Dữ liệu được mapping và chuyển đổi múi giờ/tiền tệ ra sao?
- Có transaction phân tán, eventual consistency hoặc cơ chế bù trừ không?
- Sandbox/mock có khác hệ thống thật ở điểm nào?
- Có correlation ID để nối log và trace qua các dịch vụ không?

### Ví dụ

Order Service gọi Payment Gateway:

- Gateway timeout sau khi đã nhận request thì hệ thống xử lý thế nào?
- Retry có dùng idempotency key không?
- Callback thành công đến trước response đồng bộ thì trạng thái cuối ra sao?
- Callback bị gửi lặp có tạo khoản thu trùng không?
- Chữ ký callback sai có bị từ chối và ghi nhận không?
- Số tiền và currency có khớp đơn hàng không?

Một unit test dùng mock không chứng minh tích hợp thật hoạt động. Cần ghi rõ phần thật, phần giả lập và bằng chứng còn thiếu.

## 10. Vùng rủi ro 7 — Thời gian, đồng thời và xử lý bất đồng bộ

Thời gian và thứ tự sự kiện có thể làm thay đổi kết quả dù đầu vào nghiệp vụ giống nhau.

### Câu hỏi định hướng

- Hành vi có phụ thuộc thời hạn, múi giờ, lịch hoặc ngày nghỉ không?
- Điều gì xảy ra đúng tại thời điểm hết hạn?
- Clock của ứng dụng và dependency có thể lệch nhau không?
- Hai người dùng cùng cập nhật một tài nguyên thì kết quả thế nào?
- Request lặp sau timeout có tạo tác động trùng không?
- Event có thể đến trước, sau hoặc nhiều lần không?
- SLA xử lý bất đồng bộ là bao lâu?
- Test có đang dùng sleep cố định dễ gây flaky không?
- Dữ liệu có nhất quán tức thời hay eventual consistency?
- Có thể tái hiện bằng clock giả lập, barrier hoặc concurrency test không?

### Ví dụ

Hai người cùng giữ 4 sản phẩm khi tồn kho còn 5. Test cần xác minh tổng số lượng đã giữ không vượt 5, chỉ các request hợp lệ được thành công và đơn thất bại không để lại tác động phụ trái chính sách. Một unit test tuần tự không đủ để chứng minh an toàn dưới truy cập đồng thời.

## 11. Vùng rủi ro 8 — Giao diện, khả năng sử dụng và khả năng tiếp cận

Một chức năng có thể đúng về logic nhưng người dùng không nhận ra trạng thái, không tìm thấy thao tác hoặc không thể sử dụng bằng thiết bị/phương thức tương tác cần thiết.

### Câu hỏi định hướng

- Người dùng có nhận biết đang ở đâu và bước tiếp theo là gì không?
- Nhãn, nút, thông báo và đơn vị có rõ nghĩa không?
- Trạng thái loading, success, empty và error có được thể hiện không?
- Có thể gửi thao tác lặp do nút không khóa hoặc phản hồi chậm không?
- Nội dung có bị cắt, che khuất hoặc tràn trên kích thước màn hình mục tiêu?
- Có thể thao tác bằng bàn phím và công nghệ hỗ trợ theo tiêu chí áp dụng không?
- Màu sắc có phải dấu hiệu duy nhất truyền đạt trạng thái không?
- Focus, thứ tự tab, label và thông báo lỗi có phù hợp không?
- Ngôn ngữ, định dạng ngày, số và tiền tệ có phù hợp locale không?
- Có xác nhận trước thao tác phá hủy hoặc khó hoàn tác không?

### Ví dụ

Sau khi thêm sản phẩm vào giỏ, API trả thành công nhưng UI không cập nhật số lượng hoặc thông báo. Test kỹ thuật có thể pass ở API level, trong khi test system/acceptance phát hiện người dùng không biết thao tác đã hoàn tất. Cần kiểm tra cả actual state và khả năng nhận biết trạng thái.

## 12. Vùng rủi ro 9 — Hiệu năng, tải và tài nguyên

Một chức năng đúng khi có một người dùng có thể chậm hoặc thất bại khi nhiều người dùng truy cập, dữ liệu lớn hoặc tài nguyên bị giới hạn.

### Câu hỏi định hướng

- Thời gian phản hồi mục tiêu và percentile nào được cam kết?
- Throughput cần đạt trong tải dự kiến?
- Hệ thống có hành vi gì khi tải vượt giới hạn?
- Bộ nhớ, CPU, kết nối DB, thread và queue có nguy cơ cạn không?
- Một truy vấn có suy giảm mạnh khi dữ liệu tăng không?
- Có giới hạn kích thước file, payload hoặc batch không?
- Hệ thống có backpressure, rate limit hoặc graceful degradation không?
- Sau tải cao, dịch vụ có phục hồi không?
- Độ trễ của dependency ngoài ảnh hưởng ra sao?
- Ngưỡng đo được xác định trong môi trường và cấu hình nào?

### Ví dụ

Nếu yêu cầu quy định p95 của API tìm kiếm không vượt 800 ms trong tải 200 request đồng thời trên cấu hình xác định, test phải ghi rõ dataset, thời lượng warm-up, thời gian đo, môi trường và cách tính percentile. Con số chỉ là ví dụ; ngưỡng thực tế phải được phê duyệt. Không dùng một lần gọi API đơn lẻ để kết luận hiệu năng đạt.

## 13. Vùng rủi ro 10 — Tương thích, cấu hình và triển khai

Lỗi có thể phụ thuộc trình duyệt, thiết bị, phiên bản runtime, feature flag, schema hoặc cách triển khai.

### Câu hỏi định hướng

- Các trình duyệt, hệ điều hành, thiết bị và độ phân giải nào được hỗ trợ?
- Có API hoặc client version cũ cần tương thích không?
- Feature flag bật/tắt có tạo trạng thái lỗi không?
- Cấu hình dev, test, staging và production khác nhau ở đâu?
- Migration có chạy đúng thứ tự và có rollback/forward recovery không?
- Deploy nhiều instance với phiên bản khác nhau có gây lỗi contract không?
- Secret, certificate, endpoint và quyền có được cấu hình đúng không?
- Cache cũ hoặc dữ liệu phiên bản cũ có gây sai lệch không?
- Có thể khôi phục sau deploy lỗi không?
- Smoke test nào xác nhận build đủ điều kiện để test tiếp?

### Ví dụ

Một API đổi tên trường response. Web client mới hoạt động nhưng mobile client cũ vẫn đang sử dụng. Cần kiểm tra contract/version compatibility, rollout và hành vi khi hai phiên bản chạy đồng thời. Chỉ test trên client mới không đủ để kết luận tương thích.

## 14. Vùng rủi ro 11 — Khả năng phục hồi, quan sát và vận hành

Phần mềm cần xử lý sự cố và cung cấp đủ thông tin để đội vận hành hiểu tình trạng hệ thống.

### Câu hỏi định hướng

- Khi dependency ngừng hoạt động, hệ thống fail fast hay chờ vô hạn?
- Retry có giới hạn và có thể gây tác động trùng không?
- Có fallback hoặc chế độ suy giảm được định nghĩa không?
- Log có đủ ngữ cảnh nhưng không lộ dữ liệu nhạy cảm?
- Có metric, trace, alert và correlation ID phù hợp không?
- Backup có thể khôi phục và dữ liệu có đáp ứng RPO/RTO?
- Có quy trình rollback/roll-forward và người chịu trách nhiệm?
- Queue tồn đọng hoặc dead-letter message được phát hiện thế nào?
- Sau sự cố, hệ thống có trở lại trạng thái nhất quán không?
- Có runbook và hướng dẫn xử lý sự cố được cập nhật?

### Ví dụ

Nếu email provider ngừng hoạt động, hệ thống có thể giữ event trong queue và retry theo chính sách. Test cần xác minh đơn vẫn ở trạng thái hợp lệ, thông báo không bị gửi trùng sau phục hồi và lỗi được quan sát qua metric/alert. Chỉ kiểm tra API tạo đơn trả thành công là chưa đủ.

## 15. Vùng rủi ro 12 — Quan sát kết quả, oracle và bằng chứng

Test chỉ có giá trị khi nhóm biết dựa vào đâu để kết luận.

### Câu hỏi định hướng

- Expected result đến từ yêu cầu/contract/decision nào?
- Oracle có đúng phiên bản và người phê duyệt không?
- Có điểm quan sát đáng tin cậy cho hậu điều kiện không?
- Test có chỉ kiểm tra HTTP status hoặc UI message mà bỏ qua dữ liệu không?
- Assertion có quá chặt với chi tiết không được cam kết?
- Có thể tạo false positive vì timing hoặc dữ liệu không ổn định không?
- Có thể tạo false negative vì nhánh lỗi chưa được kích hoạt không?
- Log/trace/ảnh có liên kết được với test run và build không?
- Test dùng mock có đang được diễn giải quá phạm vi?
- Nếu kết quả chưa rõ, trạng thái nên là blocked/pending clarification hay fail?

### Ví dụ

API trả HTTP 201 khi tạo đơn. Oracle có thể yêu cầu thêm: order ID hợp lệ, đơn được lưu, tổng tiền đúng, reservation được tạo và trạng thái ban đầu phù hợp. Không phải test nào cũng cần đọc DB trực tiếp, nhưng cần điểm quan sát đủ tin cậy cho claim cần chứng minh.

## 16. Vùng rủi ro 13 — Bảo trì, thay đổi và hồi quy

Test có thể trở nên lỗi thời hoặc không còn phát hiện defect sau khi sản phẩm thay đổi.

### Câu hỏi định hướng

- Test nào bị ảnh hưởng khi requirement, schema, API hoặc dependency đổi?
- Expected result có còn khớp chính sách hiện hành?
- Test cũ có đang kiểm tra chi tiết implementation đã thay đổi hợp lệ?
- Defect đã sửa có regression test tái hiện nguyên nhân gốc không?
- Test bị flaky hoặc skip có owner và thời hạn xử lý không?
- Có test trùng lặp làm suite chậm mà không thêm bằng chứng không?
- Dữ liệu test và fixture có được quản lý phiên bản?
- Có liên kết requirement–risk–test–defect–build không?
- Khi bỏ một test, rủi ro nào sẽ không còn được kiểm tra?
- Suite có được review định kỳ theo rủi ro thực tế và defect escape không?

## 17. Tổng hợp checklist thành kế hoạch test theo rủi ro

Không cần biến mọi câu hỏi thành một test case. Hãy chọn các câu hỏi có khả năng làm thay đổi quyết định, rồi liên kết chúng với rủi ro và bằng chứng.

### 17.1. Ví dụ: tính năng đặt hàng

Giả sử tính năng cho phép người mua đặt sản phẩm, áp dụng giảm giá và thanh toán qua cổng bên ngoài.

| Vùng rủi ro | Câu hỏi ưu tiên | Test condition/bằng chứng | Cấp độ gợi ý |
| --- | --- | --- | --- |
| Yêu cầu | Tổng tiền được tính theo thứ tự nào? | Xác nhận quy tắc giảm giá, thuế, phí và oracle | Review/acceptance criteria |
| Dữ liệu | Số lượng 0, âm hoặc vượt tồn? | Validation và boundary cases | Unit/API |
| Logic | Giá trị đúng ngưỡng giảm giá? | Dưới/bằng/trên ngưỡng | Unit/component |
| Trạng thái | Đơn có thể PAID khi chưa xác nhận thanh toán? | Chuyển trạng thái hợp lệ/cấm | Unit/integration |
| Phân quyền | Người khác có thể xem đơn? | Truy cập chéo chủ sở hữu/tenant | API/system security |
| Tích hợp | Gateway timeout sau khi nhận request? | Retry, idempotency và đối soát trạng thái | System integration |
| Đồng thời | Hai request cùng mua sản phẩm cuối? | Bất biến tồn kho và số đơn xác nhận | Integration/system |
| UX | Người mua biết đơn đang chờ thanh toán? | Quan sát nhiệm vụ và nội dung trạng thái | System/acceptance |
| Hiệu năng | Checkout có đáp ứng SLA? | Load profile và percentile đã duyệt | Performance/system |
| Vận hành | Gateway gián đoạn được phát hiện? | Alert, queue, retry và phục hồi | Operational/system |
| Oracle | Có căn cứ cho từng expected result? | Requirement ID, version, decision và evidence | Test review |
| Regression | Sửa tính phí ảnh hưởng luồng nào? | Impact analysis và regression suite | Nhiều cấp |

### 17.2. Ưu tiên theo rủi ro

Có thể dùng một cách chấm điểm đơn giản để sắp xếp câu hỏi:

\[
\text{Risk Priority} = \text{Likelihood} \times \text{Impact}
\]

Trong đó:

- **Likelihood:** khả năng xảy ra defect trong bối cảnh hiện tại.
- **Impact:** hậu quả nếu defect xảy ra, xét người dùng, nghiệp vụ, dữ liệu, bảo mật và vận hành.

Ví dụ thang 1–5:

| Điểm | Likelihood | Impact |
| ---: | --- | --- |
| 1 | Hiếm | Ảnh hưởng nhỏ, có workaround |
| 2 | Ít có khả năng | Ảnh hưởng giới hạn |
| 3 | Có thể xảy ra | Gián đoạn một quy trình hoặc nhóm người dùng |
| 4 | Có khả năng | Ảnh hưởng lớn, mất dữ liệu hoặc giao dịch |
| 5 | Rất có khả năng | Hậu quả nghiêm trọng về tiền, bảo mật, an toàn hoặc hoạt động cốt lõi |

Ví dụ:

| Rủi ro | Likelihood | Impact | Điểm | Ưu tiên minh họa |
| --- | ---: | ---: | ---: | --- |
| Tạo thanh toán trùng khi callback lặp | 3 | 5 | 15 | Cao |
| Sai căn lề ở trang ít dùng | 2 | 1 | 2 | Thấp |
| Người dùng không thể đặt đơn | 3 | 5 | 15 | Cao |
| Báo cáo nội bộ tải chậm hơn mục tiêu | 3 | 2 | 6 | Trung bình |

Điểm số hỗ trợ thảo luận, không thay thế phán đoán. Một rủi ro có xác suất thấp nhưng hậu quả rất nghiêm trọng vẫn có thể cần kiểm tra bắt buộc. Nhóm cần thống nhất thang đo, ngưỡng ưu tiên và người có quyền chấp nhận rủi ro.

### 17.3. Từ câu hỏi tới test case

Ví dụ câu hỏi: “Callback thanh toán lặp có tạo giao dịch trùng không?”

| Thành phần | Nội dung |
| --- | --- |
| Risk ID | R-PAY-07 |
| Claim | Một giao dịch logic chỉ được ghi nhận một lần |
| Test condition | Cùng payment reference và callback payload được gửi hai lần |
| Tiền điều kiện | Đơn đang PENDING_PAYMENT; callback đầu hợp lệ |
| Hành động | Gửi callback lần đầu rồi gửi lại cùng callback |
| Oracle | Quy tắc idempotency và contract callback đã duyệt |
| Expected result | Một giao dịch logic; trạng thái đơn không bị xử lý lặp |
| Điểm quan sát | Payment record, order state, event/audit log |
| Cấp độ | System integration; bổ sung unit/component test cho logic idempotency |

## 18. Dùng checklist trong các hoạt động nhóm

### 18.1. Trong refinement

Tester và developer dùng checklist để đặt câu hỏi trước khi code:

- Quy tắc nào chưa rõ?
- Trạng thái và ngoại lệ nào cần xác nhận?
- Có phụ thuộc ngoài hoặc rủi ro bảo mật nào?
- Expected result có thể xác định từ nguồn nào?
- Có dữ liệu và môi trường cần chuẩn bị trước?

Đầu ra mong muốn là yêu cầu rõ hơn, acceptance criteria và danh sách câu hỏi có owner; không nhất thiết phải tạo ngay toàn bộ test case.

### 18.2. Trong test design review

Review tập trung vào:

- Test có bảo vệ rủi ro quan trọng không?
- Có test trùng lặp hoặc thiếu assertion không?
- Có dữ liệu biên, negative cases và trạng thái không?
- Cấp độ test có phù hợp nơi lỗi có thể phát sinh?
- Oracle có độc lập và đáng tin?
- Phần nào bị mock hoặc nằm ngoài scope?

### 18.3. Trong exploratory testing

Checklist có thể dùng như bản đồ để mở rộng khám phá. Khi một câu trả lời bất ngờ xuất hiện:

1. Ghi lại hành động, dữ liệu và trạng thái.
2. Mô tả actual behavior.
3. Xác định requirement/oracle liên quan.
4. Tạo giả thuyết về defect hoặc lỗ hổng yêu cầu.
5. Tìm cách tái hiện và kiểm tra tác động.
6. Ghi kết quả và câu hỏi chưa được giải quyết.

Không biến mọi quan sát khác thường thành defect ngay; cần so sánh với yêu cầu có hiệu lực và xác minh điều kiện.

### 18.4. Trước phát hành

Dùng checklist để kiểm tra:

- Rủi ro cao đã có bằng chứng chưa?
- Defect nghiêm trọng còn mở là gì?
- Test blocked/not run có ảnh hưởng quyết định không?
- Có vùng nào chỉ được kiểm tra bằng mock hoặc sandbox?
- Security, performance, operational readiness và acceptance đã có căn cứ phù hợp chưa?
- Ai có thẩm quyền chấp nhận rủi ro còn lại?

## 19. Sai lầm khi dùng checklist

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Đánh dấu tất cả mục mà không có bằng chứng | Tạo cảm giác đã kiểm thử đầy đủ | Liên kết mỗi mục quan trọng với risk/test/evidence |
| Biến mọi câu hỏi thành test case | Suite phình to, trùng lặp và khó bảo trì | Chọn câu hỏi có khả năng thay đổi quyết định theo rủi ro |
| Dùng checklist chung cho mọi sản phẩm | Bỏ sót rủi ro đặc thù hoặc tạo nhiều mục không liên quan | Điều chỉnh theo domain, kiến trúc, người dùng và môi trường |
| Chỉ kiểm tra đường đi thành công | Bỏ qua dữ liệu sai, quyền, retry và ngoại lệ | Rà soát negative, boundary, state và failure paths |
| Không ghi mục N/A | Người review không biết đã xem xét hay bị bỏ quên | Ghi N/A kèm lý do |
| Dùng điểm rủi ro như sự thật tuyệt đối | Che giấu rủi ro hiếm nhưng hậu quả nghiêm trọng | Kết hợp định lượng với review chuyên môn |
| Checklist không được cập nhật | Câu hỏi lỗi thời hoặc thiếu rủi ro mới | Review sau incident, thay đổi và defect escape |
| Dùng checklist thay oracle | Expected result vẫn mơ hồ | Tìm nguồn chuẩn và phê duyệt quy tắc |

## 20. Bài tập vận dụng và đáp án tham khảo

### Bài tập 1 — Chọn vùng rủi ro

Tính năng đăng nhập hỗ trợ email, mật khẩu và xác thực đa yếu tố.

**Câu hỏi:** Nêu ít nhất sáu vùng rủi ro và một câu hỏi cho mỗi vùng.

**Đáp án gợi ý:**

- Yêu cầu: tài khoản bị khóa có được khôi phục đăng nhập không?
- Dữ liệu: email viết hoa, khoảng trắng hoặc định dạng sai được xử lý thế nào?
- Logic: số lần nhập sai trước khi khóa là bao nhiêu?
- Trạng thái: OTP đã dùng có thể dùng lại không?
- Bảo mật: người không có quyền có thể dò tài khoản tồn tại không?
- Thời gian: OTP hết hạn đúng thời điểm nào?
- Tích hợp: identity provider timeout thì trạng thái phiên ra sao?
- UX: thông báo có giúp người dùng xử lý mà không tiết lộ thông tin nhạy cảm không?

### Bài tập 2 — Chuyển câu hỏi thành test

Câu hỏi: “Người dùng không phải chủ sở hữu có thể xem đơn bằng cách thay order ID không?”

**Nhiệm vụ:** Viết tiền điều kiện, hành động, oracle, expected result và điểm quan sát.

**Đáp án gợi ý:**

- Tiền điều kiện: người dùng A và B có hai đơn riêng; A không có quyền hỗ trợ.
- Hành động: đăng nhập A, gọi API chi tiết với order ID của B.
- Oracle: chính sách quyền sở hữu và API authorization.
- Expected: từ chối theo contract, không trả dữ liệu đơn và không thay đổi trạng thái.
- Điểm quan sát: response, audit log và dữ liệu không bị sửa.

### Bài tập 3 — Phân biệt checklist với test case

Mục checklist: “Đã kiểm tra request lặp chưa?”

**Câu hỏi:** Vì sao đây chưa phải test case hoàn chỉnh?

**Đáp án gợi ý:** Chưa có tiền điều kiện, dữ liệu, hành động cụ thể, expected result và oracle. Cần xác định request nào được gửi lặp, trong khoảng thời gian/trạng thái nào, tác động nào không được lặp và quan sát ở đâu.

### Bài tập 4 — Ưu tiên rủi ro

Hai rủi ro:

- A: lỗi màu sắc ở trang ít dùng, likelihood 4, impact 1.
- B: thanh toán trùng khi callback lặp, likelihood 2, impact 5.

**Câu hỏi:** Theo tích likelihood × impact, ưu tiên thế nào? Có cần thêm nhận định nào?

**Đáp án gợi ý:** A = 4, B = 10 nên B có điểm cao hơn. Dù likelihood thấp hơn, tác động tài chính lớn khiến B cần ưu tiên. Nhóm vẫn phải xem thêm yêu cầu tuân thủ, khả năng phát hiện và mức độ nghiêm trọng; không dựa duy nhất vào tích số.

### Bài tập 5 — Tìm vùng rủi ro còn thiếu

Test suite của checkout có unit test tính tổng và UI test tạo đơn thành công. Không có test callback, retry, phân quyền hoặc timeout.

**Câu hỏi:** Những vùng nào cần xem xét bổ sung?

**Đáp án gợi ý:** Tích hợp thanh toán, trạng thái đơn, idempotency, callback lặp/đến trễ, quyền, timeout, dữ liệu và hậu điều kiện thanh toán. Chọn test theo contract và rủi ro, không cần tạo mọi biến thể nếu không có căn cứ.

### Bài tập 6 — Xử lý mục N/A

Checklist có mục “hỗ trợ nhiều tenant”, nhưng ứng dụng chỉ phục vụ một tổ chức độc lập.

**Câu hỏi:** Có nên bỏ mục đó mà không ghi gì?

**Đáp án gợi ý:** Nên ghi N/A và lý do dựa trên kiến trúc/phạm vi đã xác nhận. Nếu tương lai có thể mở multi-tenant, ghi nhận đây là giả định/phạm vi hiện tại và xem lại khi kiến trúc thay đổi.

### Bài tập 7 — Từ checklist tới regression

Một defect đã xảy ra vì đơn bị xác nhận dù giữ hàng thất bại.

**Câu hỏi:** Cập nhật checklist và test suite thế nào?

**Đáp án gợi ý:** Bổ sung câu hỏi về thứ tự chuyển trạng thái, rollback/compensation, timeout và hậu điều kiện giữ hàng. Thêm regression test ở cấp component integration và system để xác minh đơn không CONFIRMED khi giữ hàng thất bại; bổ sung unit test cho logic chuyển trạng thái nếu có thể cô lập.

## 21. Checklist thực hành cho người thiết kế test

- [ ] Đã hiểu mục tiêu người dùng, quy tắc nghiệp vụ và phạm vi.
- [ ] Đã xác minh nguồn yêu cầu, phiên bản và người có thẩm quyền.
- [ ] Đã xem xét dữ liệu hợp lệ, biên, sai kiểu, trùng và dữ liệu nhạy cảm.
- [ ] Đã xem xét logic, thứ tự quy tắc, giá trị mặc định và ngoại lệ.
- [ ] Đã xác định trạng thái hợp lệ, chuyển trạng thái cấm và tác động phụ.
- [ ] Đã xem xét vai trò, quyền sở hữu, tenant và rò rỉ dữ liệu.
- [ ] Đã xác định contract, dependency, timeout, retry và tích hợp.
- [ ] Đã xem xét thời gian, đồng thời, idempotency và xử lý bất đồng bộ.
- [ ] Đã xem xét UI, khả năng sử dụng, khả năng tiếp cận và locale.
- [ ] Đã xác định ngưỡng hiệu năng và điều kiện đo khi áp dụng.
- [ ] Đã xem xét cấu hình, tương thích, triển khai và phục hồi.
- [ ] Mỗi rủi ro quan trọng có test condition, oracle và điểm quan sát.
- [ ] Đã ưu tiên theo rủi ro và ghi lý do N/A/blocked.
- [ ] Đã review test trùng lặp, test thiếu assertion và phần chỉ dùng mock.
- [ ] Bằng chứng và rủi ro còn lại được ghi rõ cho quyết định tiếp theo.

---

## Ghi nhớ

Checklist theo vùng rủi ro là bộ câu hỏi giúp người thiết kế test nhìn rộng hơn luồng thành công. Hãy rà soát yêu cầu, dữ liệu, logic, trạng thái, phân quyền, tích hợp, thời gian, giao diện, hiệu năng, cấu hình, vận hành và oracle. Chuyển các câu hỏi quan trọng thành claim, test condition, test case và expected result có căn cứ; ưu tiên theo khả năng xảy ra và hậu quả. Checklist không thay thế test basis, oracle, phân tích theo bối cảnh hoặc bằng chứng thực thi. Đánh dấu một mục không có nghĩa rủi ro đã được kiểm soát. Một checklist hữu ích phải giúp nhóm **đặt đúng câu hỏi, chọn đúng test và nhìn rõ phần rủi ro chưa được chứng minh**.
