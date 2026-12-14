# Một chức năng đúng đặc tả nhưng chưa giải quyết nhu cầu người dùng

> **Chương: Xác minh và xác nhận** — Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**.  
> Một tính năng có thể được lập trình đúng theo tài liệu, vượt qua những bài kiểm thử đã thiết kế và không có lỗi kỹ thuật được phát hiện, nhưng người dùng vẫn không hoàn thành được công việc của họ. Tình huống này làm nổi bật sự khác biệt giữa **verification (xác minh)** và **validation (xác nhận tính phù hợp)**: kiểm tra sản phẩm có đáp ứng đặc tả và kiểm tra sản phẩm có phục vụ đúng nhu cầu sử dụng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích tại sao **đúng đặc tả** là điều quan trọng nhưng chưa đủ để kết luận **đáp ứng nhu cầu người dùng**.
2. Phân biệt đối tượng, câu hỏi, kỹ thuật và giới hạn của verification và validation; tránh hiểu nhầm rằng chúng tương ứng cứng nhắc với hai cấp độ kiểm thử riêng biệt.
3. Phân tích một tình huống cụ thể: tính năng tra cứu đơn hàng hoạt động đúng mã đơn nhưng không giúp nhân viên hỗ trợ khi khách hàng chỉ cung cấp số điện thoại.
4. Xây dựng chuỗi liên kết **nhu cầu → mục tiêu → yêu cầu → tiêu chí chấp nhận → kiểm thử → bằng chứng sử dụng thực tế**.
5. Thiết kế test case, dữ liệu, môi trường, hoạt động kiểm thử thủ công/tự động và chỉ số đánh giá theo rủi ro.
6. Phân loại trường hợp cần sửa **defect**, trường hợp cần bổ sung/làm rõ **requirement**, và trường hợp cần nghiên cứu lại **giả định về người dùng**.

## 2. Đúng đặc tả và đúng nhu cầu là hai câu hỏi khác nhau

Trong phát triển phần mềm, nhóm thường đi từ vấn đề thực tế đến tài liệu yêu cầu, thiết kế, mã nguồn và bản phát hành. Mỗi bước có thể tạo ra sai lệch:

- **Nhu cầu thực tế chưa được hiểu đủ:** tài liệu mô tả một cách làm mà người dùng hiếm khi thực hiện.
- **Yêu cầu được diễn đạt không chính xác:** người viết tài liệu bỏ sót điều kiện, đối tượng, ngữ cảnh hoặc ngoại lệ.
- **Hiện thực khác yêu cầu:** lập trình viên hiểu sai hoặc mã có defect.
- **Kiểm thử quá hẹp:** các test chỉ đối chiếu một vài trường hợp thuận lợi và không đại diện cho công việc thật.
- **Bối cảnh thay đổi:** quy trình, quy định, công cụ, thiết bị và hành vi người dùng đã khác lúc đặc tả được thống nhất.

Hai hoạt động sau có mục đích bổ trợ cho nhau:

| Góc nhìn | **Verification — Xác minh** | **Validation — Xác nhận tính phù hợp** |
| --- | --- | --- |
| Câu hỏi cốt lõi | **“Chúng ta có xây dựng đúng theo các yêu cầu và tiêu chuẩn đã định không?”** | **“Chúng ta có xây dựng thứ phù hợp với nhu cầu và mục đích sử dụng thực tế không?”** |
| Điểm đối chiếu | Yêu cầu, thiết kế, hợp đồng API, quy tắc nghiệp vụ, tiêu chí chấp nhận, chuẩn kỹ thuật | Công việc/ngữ cảnh của người dùng, mục tiêu sản phẩm, điều kiện vận hành, kết quả người dùng cần đạt |
| Đối tượng | Có thể là đặc tả, thiết kế, mã nguồn, thành phần phần mềm, hệ thống hoặc tài liệu | Sản phẩm hoặc giải pháp trong điều kiện sử dụng dự kiến; có thể đánh giá từ nguyên mẫu đến bản chạy thật |
| Hoạt động điển hình | Review yêu cầu, review thiết kế, static analysis, unit test, integration test, system test đối chiếu yêu cầu | Phỏng vấn/quan sát nhiệm vụ, thử nguyên mẫu, usability test, UAT theo kịch bản thực tế, pilot, phân tích kết quả sử dụng |
| Bằng chứng | Điều kiện chấp nhận được thỏa, test có oracle rõ, log/kết quả gắn với phiên bản | Người dùng hoàn thành nhiệm vụ, tốc độ/độ chính xác/khả năng tiếp cận đủ tốt, nhu cầu và ràng buộc được thỏa |
| Giới hạn | Đặc tả sai hoặc thiếu vẫn có thể được hiện thực “đúng” | Người dùng nói thích chưa chứng minh hệ thống an toàn, chính xác hoặc đáp ứng mọi yêu cầu kỹ thuật |

Hai câu hỏi này không phải hai giai đoạn tách biệt hoàn toàn. Một cuộc **review yêu cầu** vừa có thể xác minh tài liệu nhất quán vừa làm lộ giả định sai về nhu cầu. Một **system test** có thể cung cấp bằng chứng verification, còn **UAT** có thể đóng góp cả hai nếu tiêu chí chấp nhận xuất phát từ công việc thực. Điểm phân biệt nằm ở **điều đang được đối chiếu và điều muốn kết luận**, không nằm ở tên công cụ kiểm thử.

### 2.1. Bốn trạng thái có thể xảy ra

| Phù hợp đặc tả? | Phù hợp nhu cầu thực tế? | Ý nghĩa |
| :---: | :---: | --- |
| **Có** | **Có** | Mục tiêu mong muốn: hiện thực đáp ứng quy tắc và phục vụ công việc thực tế, trong phạm vi đã đánh giá. |
| **Có** | **Không** | **Trọng tâm bài học:** hệ thống làm đúng điều được yêu cầu nhưng điều đó chưa giải quyết vấn đề gốc. |
| **Không** | **Có, trong một tình huống** | Người dùng có thể hoàn thành một tác vụ, nhưng hệ thống vẫn vi phạm đặc tả; có thể tạo lỗi ở tình huống khác hoặc rủi ro tuân thủ. |
| **Không** | **Không** | Cần xem lại cả đặc tả/hiện thực lẫn sự phù hợp với người dùng. |

Không thể kết luận “phù hợp nhu cầu” chỉ bằng một cuộc biểu quyết. Cần nêu **ai là người dùng**, **họ làm công việc gì**, **tiêu chí thành công nào được thống nhất** và **bằng chứng nào đã thu được**.

## 3. Ví dụ xuyên suốt: tra cứu đơn hàng cho nhân viên hỗ trợ

### 3.1. Bối cảnh và đặc tả ban đầu

Một doanh nghiệp có đội chăm sóc khách hàng (CSKH) hỗ trợ tra cứu trạng thái giao hàng. Nhóm sản phẩm ghi nhận yêu cầu sau:

> **REQ-ORDER-01:** Trong trang hỗ trợ, nhân viên được cấp quyền nhập **mã đơn hàng chính xác** và nhấn “Tìm kiếm”. Nếu đơn hàng với mã đó nằm trong phạm vi nhân viên được phép truy cập, hệ thống hiển thị mã đơn, trạng thái giao hàng và thời điểm cập nhật gần nhất. Nếu không tìm thấy, hiển thị “Không tìm thấy đơn hàng”.

Tiêu chí chấp nhận kỹ thuật được nhóm thống nhất:

1. Nhập mã `DH-1001` tồn tại trong phạm vi truy cập → hiện đúng đơn `DH-1001` và trạng thái.
2. Nhập mã không tồn tại → hiện thông báo không tìm thấy, không hiển thị thông tin của đơn khác.
3. Kết quả chỉ chứa thông tin của đơn mà nhân viên có quyền xem.
4. Hành vi trên được kiểm tra với bản build, dữ liệu và cấu hình đã xác định.

Đội phát triển tạo được chức năng tìm theo mã. Những phép kiểm tra trên đều đạt trong môi trường kiểm thử. Nếu chỉ nhìn vào REQ-ORDER-01, nhóm có bằng chứng rằng **hiện thực phù hợp đặc tả** trong phạm vi đã thử.

Nhưng khi quan sát một ca hỗ trợ thật, nhóm phát hiện khách hàng thường nói:

> “Tôi muốn biết đơn hàng của mình đến đâu rồi. Tôi chỉ nhớ số điện thoại dùng để đặt hàng; tôi không có mã đơn.”

Nhân viên phải yêu cầu khách tìm email xác nhận, mở lại ứng dụng hoặc nhờ bộ phận khác tra cứu mã trước khi dùng được tính năng. **Tính năng tìm theo mã làm đúng điều được viết**, song **không giúp hoàn thành công việc nhanh chóng trong tình huống phổ biến này**.

Đây là **khoảng trống giữa đặc tả giải pháp và nhu cầu thực tế**, không nhất thiết là một defect trong thuật toán tìm theo mã.

### 3.2. Phân tích hai góc nhìn trên cùng một ca

| Góc nhìn | Câu hỏi | Bằng chứng trong ví dụ |
| --- | --- | --- |
| Verification | Nhập mã hợp lệ có tìm đúng đơn không? | Test nhập `DH-1001` và so sánh mã, trạng thái trả về |
| Verification | Mã không tồn tại có được xử lý đúng không? | Test trả thông báo không tìm thấy theo đặc tả |
| Verification | Nhân viên không đủ quyền có bị lộ đơn không? | Test phân quyền ở API và giao diện |
| Validation | Trong cuộc gọi thật, nhân viên **có sẵn mã đơn** để bắt đầu thao tác không? | Quan sát công việc, phân tích cuộc gọi đã được phép sử dụng |
| Validation | Khi chỉ có thông tin khách thực sự cung cấp, nhân viên có **tìm đúng đơn** trong thời gian chấp nhận được không? | Bài thử theo nhiệm vụ với người dùng đại diện |
| Validation | Cách tìm kiếm có đáp ứng quy định bảo vệ thông tin cá nhân và tránh nhầm đơn không? | Đánh giá quy trình xác minh danh tính, quyền hạn và kết quả sử dụng |

**Phân biệt hai câu hỏi “đúng”**: test tự động trả lời rất tốt “hàm xử lý mã đơn có đúng không?”, còn quan sát nghiệp vụ giúp trả lời “người dùng có đủ thông tin và thao tác khả thi để sử dụng chức năng không?”.

### 3.3. Mã và test đều đúng trong phạm vi đã đặc tả

Đoạn Python sau chỉ minh họa phần **tra cứu theo mã chính xác** trên những đơn đã được lọc theo quyền ở tầng gọi hàm. Đây là ví dụ độc lập để giải thích khoảng trống yêu cầu, không phải mã từ một hệ thống có thật.

```python
# order_search.py
from typing import Optional


def find_order_by_code(
    visible_orders: list[dict[str, str]],
    order_code: str,
) -> Optional[dict[str, str]]:
    """Tìm đơn đúng mã trong danh sách đã được kiểm tra quyền truy cập."""
    for order in visible_orders:
        if order["code"] == order_code:
            return order
    return None
```

Một bộ unit test tương ứng:

```python
# test_order_search.py
from order_search import find_order_by_code


def test_find_existing_order_by_exact_code():
    orders = [
        {"code": "DH-1001", "status": "Đang giao"},
        {"code": "DH-1002", "status": "Đã giao"},
    ]
    assert find_order_by_code(orders, "DH-1001") == orders[0]


def test_unknown_code_returns_none():
    orders = [{"code": "DH-1001", "status": "Đang giao"}]
    assert find_order_by_code(orders, "DH-9999") is None


def test_empty_visible_list_returns_none():
    assert find_order_by_code([], "DH-1001") is None
```

Các test trên có thể đạt với hiện thực minh họa. Tuy nhiên, **không có test nào kiểm chứng việc tìm đơn khi khách hàng không biết mã** vì kịch bản đó chưa được mô tả trong đặc tả. Hàm cũng chưa tự đảm bảo phân quyền: trong hệ thống thật, phân quyền phải được xác thực ở các tầng phù hợp và cần test riêng.

**Lưu ý học thuật:** Mã và test minh họa cho cách suy luận, không phải tuyên bố rằng test đã được chạy hoặc một phiên bản thực tế đã được chứng nhận chất lượng. Một bộ unit test xanh cũng không chứng minh không còn defect khác.

### 3.4. Vì sao đội dự án có thể bỏ sót?

Quá trình làm sản phẩm có thể diễn ra như sau:

```mermaid
flowchart TD
    A["Mục tiêu: hỗ trợ khách tìm trạng thái đơn nhanh"] --> B["Giả định: khách/nhân viên luôn có mã đơn"]
    B --> C["REQ-ORDER-01: tìm bằng mã đơn chính xác"]
    C --> D["Code + test đối chiếu đặc tả"]
    D --> E["Verification đạt trong phạm vi test"]
    E --> F["Người dùng thực tế chỉ có số điện thoại"]
    F --> G["Nhiệm vụ tra cứu vẫn tốn thời gian hoặc không hoàn thành"]
    G --> H["Validation: kiểm tra lại giả định và nhu cầu"]
    H --> I["Cập nhật yêu cầu, thiết kế và kế hoạch kiểm thử"]
    I --> C
```

Vấn đề không nhất thiết nằm ở lập trình viên hay tester. **Giả định “luôn có mã đơn” chưa được xác nhận** đã dẫn đến một đặc tả quá hẹp. Muốn xử lý gốc rễ, phải quay lại mục tiêu và ngữ cảnh sử dụng.

## 4. Một cách truy vết đầy đủ: từ công việc cần làm tới bằng chứng

Một yêu cầu cấp chức năng như “tìm đơn bằng mã” là một **giải pháp cụ thể**. Để đánh giá nó có phù hợp hay không, nên ghi thêm các lớp thông tin:

| Lớp | Câu hỏi cần trả lời | Ví dụ minh họa |
| --- | --- | --- |
| **Vấn đề / nhu cầu** | Người dùng đang cố hoàn thành công việc gì và vì sao? | Khi nhận cuộc gọi, nhân viên cần xác định đúng đơn để trả lời trạng thái giao hàng. |
| **Bối cảnh** | Khi bắt đầu tác vụ, họ thường có thông tin, thiết bị, quyền hạn nào? | Khách có thể chỉ cung cấp số điện thoại; nhân viên dùng giao diện CSKH trên máy tính. |
| **Mục tiêu đo được** | Thế nào được coi là giải quyết đủ tốt? | Tỷ lệ tìm **đúng đơn** trong thời gian mục tiêu, với quy trình xác minh danh tính an toàn. |
| **Yêu cầu giải pháp** | Hệ thống cần hỗ trợ hành vi nào? | Tìm bằng mã; có thể bổ sung luồng tìm bằng thông tin khác sau khi đánh giá quyền và chính sách. |
| **Tiêu chí chấp nhận** | Các đầu vào/đầu ra và giới hạn cụ thể là gì? | Mã đúng → kết quả đúng; không có quyền → không tiết lộ; nhiều đơn → có cách xác định đơn phù hợp. |
| **Verification** | Hiện thực đã thỏa những tiêu chí này trên build nào chưa? | Unit, API, integration, security và UI tests với oracle rõ. |
| **Validation** | Người dùng thực hiện công việc trong bối cảnh thật/đại diện có thành công không? | Task observation, pilot, tỷ lệ hoàn thành, thời gian, lỗi chọn nhầm, phản hồi người dùng. |

Khi các lớp trên được liên kết, nhóm có thể truy vết **hai chiều**:

- **Từ mục tiêu tới mã:** “Giảm thời gian tìm đúng đơn” → các tình huống cần phục vụ → yêu cầu → thành phần hiện thực → test → dữ liệu sử dụng sau bàn giao.
- **Từ một báo cáo thất bại trở lại:** “Nhân viên không tìm được đơn” → nhiệm vụ gặp khó ở bước nào → yêu cầu nào không bao phủ → giả định người dùng nào chưa đúng.

Một ma trận truy vết hữu ích không chỉ ghi “REQ-ORDER-01 có 10 test”. Nó còn giúp trả lời: **10 test này chứng minh điều gì và có bao phủ những kịch bản tạo giá trị cao nhất không?**

### 4.1. Cùng một tính năng, nhiều nhóm người dùng

Không nên gọi chung “người dùng” mà không phân nhóm. Trong hệ thống đơn hàng:

- **Nhân viên CSKH** cần tìm đúng đơn trong cuộc gọi, có thể nhìn thấy nhiều đơn theo quyền được cấp.
- **Khách hàng** muốn tự xem trạng thái và thường có email, số điện thoại hoặc lịch sử mua hàng, nhưng phải bảo vệ quyền riêng tư.
- **Quản lý CSKH** muốn giảm thời gian xử lý và tần suất chuyển cuộc gọi.
- **Nhân viên bảo mật / pháp chế / vận hành** quan tâm việc truy cập thông tin đơn hàng hợp lệ và có dấu vết.

Một cách tra cứu thuận tiện cho nhân viên có thể tạo **rủi ro lộ thông tin cá nhân** nếu áp dụng y nguyên cho khách chưa đăng nhập. Validation phải đánh giá cả **tính hữu ích và các ràng buộc an toàn/được phép sử dụng**; không phải cứ đáp ứng lời đề nghị đầu tiên của người dùng là giải pháp phù hợp.

## 5. Thu thập bằng chứng nhu cầu trước khi sửa tính năng

Trước khi viết yêu cầu “tìm bằng số điện thoại”, nhóm cần kiểm tra xem đó có thực sự là phương án phù hợp hay không. Có thể khách có nhiều đơn trên cùng số điện thoại, nhân viên chưa xác minh danh tính, hoặc quy định nội bộ cấm tra cứu theo thông tin cá nhân nếu chưa có bước kiểm soát.

### 5.1. Phát biểu giả định như một điều cần kiểm chứng

Ví dụ:

| Giả định | Bằng chứng nên tìm | Nếu giả định sai thì sao? |
| --- | --- | --- |
| Nhân viên thường có mã đơn | Quan sát cuộc gọi, nhật ký tác vụ được phép phân tích, phỏng vấn người dùng | Tìm theo mã không đủ để hỗ trợ phần lớn tác vụ |
| Số điện thoại có thể xác định chính xác một đơn | Kiểm tra tỷ lệ nhiều đơn trên cùng số, dữ liệu giả lập/ẩn danh | Cần bước chọn/đối chiếu đơn, không tự mở đơn đầu tiên |
| Tra cứu bằng điện thoại được phép | Rà soát quyền, quy trình xác minh khách, yêu cầu bảo vệ dữ liệu | Cần thiết kế luồng xác minh hoặc phương án định danh khác |
| Thêm một ô tìm kiếm sẽ giảm thời gian xử lý | Nghiên cứu tác vụ, thử nguyên mẫu, pilot và so sánh trước/sau | Có thể phải thiết kế lại toàn bộ luồng hỗ trợ thay vì chỉ thêm trường |

**Lưu ý:** quan sát rằng một nhân viên gặp khó khăn chưa đủ để kết luận toàn đội có nhu cầu giống hệt. Phải chọn nhóm người dùng và tình huống đại diện, ghi cách lấy mẫu, kiểm tra ngoại lệ, đồng thời nhận diện thiên lệch.

### 5.2. Các phương pháp validation và câu hỏi phù hợp

| Phương pháp | Cách dùng | Bằng chứng và giới hạn |
| --- | --- | --- |
| **Phỏng vấn theo tình huống** | Hỏi nhân viên về cuộc gọi gần đây, thông tin có sẵn, bước họ thực hiện và chỗ bị kẹt | Hiểu động cơ và bối cảnh; câu trả lời hồi tưởng có thể sai lệch |
| **Quan sát công việc thực** | Theo dõi các ca xử lý hợp lệ theo chính sách nội bộ, ghi bước thao tác và cách xử lý ngoại lệ | Thấy hành vi và công cụ thực; cần bảo vệ dữ liệu khách hàng |
| **Thử nguyên mẫu (prototype test)** | Đưa ra phương án tìm theo mã, số điện thoại đã xác minh hoặc lọc danh sách, yêu cầu hoàn thành nhiệm vụ | Phát hiện trở ngại sớm trước khi viết mã hoàn chỉnh |
| **Usability test theo nhiệm vụ** | Người dùng đại diện tự thực hiện tác vụ với dữ liệu thử; quan sát kết quả và khó khăn | Đo mức hoàn thành và thao tác; cần kịch bản không dẫn dắt |
| **UAT theo quy trình nghiệp vụ** | Đại diện nghiệp vụ kiểm tra việc tra cứu và phối hợp xử lý cuộc gọi | Chứng minh phù hợp với tiêu chí nghiệp vụ được đồng thuận; không thay thế kiểm thử kỹ thuật |
| **Pilot / triển khai giới hạn** | Theo dõi một nhóm sử dụng thực tế, có phương án hỗ trợ/khôi phục | Có bằng chứng trong môi trường gần thực tế; cần tách tác động của quy trình, lưu lượng, đào tạo |
| **Phân tích hành vi sau phát hành** | Theo dõi tỷ lệ tra cứu thành công, thao tác lặp, thời gian và các lỗi theo chính sách dữ liệu | Phát hiện thay đổi theo thời gian; chỉ số dùng sai dễ dẫn tới kết luận sai |

**Không nên đánh đồng “người dùng thích giao diện” với “đã giải quyết vấn đề”.** Một màn hình đẹp có thể được đánh giá cao nhưng vẫn trả sai đơn; ngược lại, chức năng chính xác nhưng khó dùng có thể khiến người dùng quay lại thao tác thủ công.

## 6. Thiết kế một bài thử validation theo nhiệm vụ

Để làm rõ sự khác biệt với test chức năng, xét một **kịch bản nghiên cứu giả định**:

> Nhân viên đang hỗ trợ khách hàng gọi điện. Khách cung cấp số điện thoại đã sử dụng khi đặt hàng, nhưng không đọc được mã đơn. Nhân viên đã hoàn thành bước xác minh danh tính được quy định. Hãy tìm **đúng đơn** gần nhất mà khách đang hỏi và báo trạng thái giao hàng.

### 6.1. Định nghĩa kết quả trước khi thử

| Thuộc tính | Cách ghi nhận đề xuất |
| --- | --- |
| **Task success** | Tìm **đúng đơn**, xem **đúng trạng thái** và hoàn thành quy trình xác minh; không chọn nhầm đơn khác |
| **Time on task** | Tính từ lúc nhân viên có thông tin do khách cung cấp đến khi xác nhận đúng trạng thái |
| **Error rate** | Số lần truy cập/chọn nhầm đơn, bỏ qua bước xác minh hoặc yêu cầu khách làm thêm thao tác không cần thiết |
| **Workaround** | Có phải chuyển bộ phận, xin mã đơn, dùng bảng tính khác hoặc nhờ người có quyền cao hơn? |
| **User feedback** | Điểm khó hiểu, thông tin thiếu, nơi mất thời gian và mức tự tin khi trả lời khách |
| **Giới hạn an toàn** | Không hiển thị dữ liệu của khách khác và không bỏ qua quyền truy cập để tăng tỷ lệ thành công |

Một **mục tiêu thử nghiệm minh họa** do chủ sản phẩm và nhóm nghiệp vụ có thể thống nhất trước là: “Ít nhất 10 trong 12 tác vụ tìm được đúng đơn trong tối đa 90 giây, không có vi phạm quy trình xác minh.” Các con số này **chỉ là ví dụ để học thiết kế phép đo**; chúng không phải chuẩn ngành hoặc mục tiêu tự động đúng cho mọi sản phẩm.

Giả sử ở lần thử ban đầu với 12 tác vụ chỉ có số điện thoại, **2/12** hoàn thành đúng trong 90 giây, phần lớn phải hỏi lại mã. Có thể ghi nhận:

- Tỷ lệ hoàn thành trong điều kiện đã định: **2/12 = 16,7%**.
- Có bằng chứng rằng giải pháp “chỉ tìm bằng mã” **chưa phục vụ tốt nhóm tình huống được thử**.
- Chưa được suy rộng thành “mọi nhân viên chỉ có 16,7% tỷ lệ thành công”; mẫu nhỏ và cách chọn tác vụ có giới hạn.
- Chưa được kết luận “chỉ cần thêm tìm theo số điện thoại là sẽ đạt mục tiêu”; phương án mới cũng phải được kiểm chứng.

### 6.2. Tránh những lỗi thiết kế nghiên cứu phổ biến

1. **Không hướng dẫn trước cách tìm:** nếu mục tiêu là phát hiện công việc người dùng tự nhiên, hãy đưa nhiệm vụ và thông tin họ thường nhận được; không nói “hãy bấm vào ô tìm theo mã”.
2. **Không tráo đổi định nghĩa thành công sau khi thấy kết quả:** nếu mục tiêu là tìm đúng đơn trong 90 giây, không nên đổi thành “đã mở được màn hình tìm kiếm” để báo cáo tốt hơn.
3. **Không dùng một bộ dữ liệu quá sạch:** cần có khách có nhiều đơn, trạng thái khác nhau, đơn bị hủy, thông tin gần giống hoặc thiếu một phần theo phạm vi hợp lệ.
4. **Không sử dụng dữ liệu nhạy cảm tùy tiện:** chuẩn bị dữ liệu thử hoặc xử lý thông tin theo quyền và chính sách, tránh để người quan sát xem dữ liệu khách thật ngoài nhu cầu.
5. **Không chỉ đo thời gian:** tìm nhanh nhưng sai đơn hoặc lộ dữ liệu là thất bại nghiêm trọng.
6. **Phân biệt kịch bản có thể làm và không thể làm:** nếu người dùng thiếu thông tin để xác minh, kết quả đúng có thể là **từ chối truy cập và hướng dẫn quy trình tiếp theo**, không phải cố hiển thị một đơn bằng mọi giá.

## 7. Biến bằng chứng validation thành yêu cầu mới có thể xác minh

Kết quả nghiên cứu có thể cho thấy cần một luồng tìm kiếm phù hợp với thông tin người dùng thực sự có. Nhóm nên so sánh nhiều phương án: tra cứu bằng dữ liệu đã xác minh, tạo một mã tra cứu từ kênh xác thực, hỗ trợ lịch sử đơn khi khách đăng nhập, hoặc phối hợp với hệ thống CSKH hiện có.

Giả sử sau khi đánh giá quy trình và bảo vệ dữ liệu, nhóm thống nhất **minh họa** phương án cho nhân viên đủ quyền:

> **REQ-ORDER-02:** Sau khi hoàn tất bước xác minh khách hàng theo quy trình, nhân viên CSKH được cấp quyền có thể tra cứu các đơn thuộc phạm vi được phép bằng số điện thoại đã được chuẩn hóa. Nếu có nhiều đơn phù hợp, hệ thống cung cấp đủ thông tin **được phép hiển thị** để phân biệt; không tự xác định một đơn bất kỳ là đơn khách đang hỏi.

> **REQ-SEC-02:** Người chưa được cấp quyền hoặc chưa qua bước xác minh bắt buộc không thể nhận thông tin đơn hàng của khách khác thông qua tính năng này. Các lượt tra cứu được ghi nhận theo chính sách truy cập và bảo vệ dữ liệu áp dụng.

Hai ví dụ trên là **đề xuất yêu cầu sau khi giả định đã được xác nhận**, không phải quyết định rằng tìm theo số điện thoại luôn được phép. Thiết kế thực tế cần được người chịu trách nhiệm nghiệp vụ, bảo mật và dữ liệu chấp thuận.

### 7.1. Viết tiêu chí chấp nhận ở dạng có thể kiểm tra

| ID tiêu chí | Điều kiện | Hành vi mong đợi |
| --- | --- | --- |
| AC-02-01 | Nhân viên đúng quyền, khách đã được xác minh, số chuẩn hóa khớp một đơn thuộc phạm vi truy cập | Hiển thị đúng đơn và trạng thái được phép xem |
| AC-02-02 | Nhân viên đúng quyền, số khớp nhiều đơn | Hiển thị danh sách phù hợp; yêu cầu xác định đúng đơn, không tự mở một kết quả bất kỳ |
| AC-02-03 | Không có đơn phù hợp trong phạm vi truy cập | Thông báo không tìm thấy theo hợp đồng giao diện/API; không để lộ đơn ngoài quyền |
| AC-SEC-01 | Người không đủ quyền hoặc chưa hoàn thành bước xác minh bắt buộc | Từ chối thao tác và không tiết lộ dữ liệu đơn |
| AC-02-04 | Số được nhập ở các định dạng cho phép (ví dụ dấu cách, mã quốc gia) | Chuẩn hóa và đối chiếu nhất quán theo quy tắc đã định |
| AC-02-05 | Khách cung cấp thông tin không đủ để xác minh | Hướng dẫn bước xử lý tiếp theo; không vượt qua quy trình xác minh |

Cần làm rõ thêm **cách chuẩn hóa số điện thoại, hành vi với số dùng chung, phạm vi nhân viên, giới hạn tần suất, thời gian lưu log và dữ liệu được phép hiển thị** trước khi triển khai. Nếu chưa định nghĩa, một test không thể tự quyết thế nào là đúng cho các tình huống này.

### 7.2. Ma trận truy vết được cập nhật

| Mục tiêu / nhu cầu | Yêu cầu | Verification dự kiến | Validation dự kiến |
| --- | --- | --- | --- |
| Tra cứu đơn khi khách biết mã | REQ-ORDER-01 | Unit/API test tìm đúng mã, không tìm thấy và quyền | Task test với nhân viên có mã |
| Tra cứu khi khách chỉ có số đã xác minh | REQ-ORDER-02 | Unit test chuẩn hóa, integration/API test một/nhiều đơn | Task test tình huống khách không có mã; quan sát tỷ lệ tìm **đúng đơn** |
| Không tiết lộ dữ liệu đơn trái phép | REQ-SEC-02 | Permission, API, security test; đánh giá logging | Kiểm tra quy trình xác minh và thao tác với vai trò đại diện |
| Giảm thời gian xử lý cuộc gọi | Mục tiêu nghiệp vụ liên quan REQ-ORDER-01/02 | Kiểm tra hành vi và hiệu năng theo yêu cầu kỹ thuật | Thời gian hoàn thành, tỷ lệ chuyển tuyến, số bước xử lý, tác động trong pilot |

**Ý nghĩa của truy vết:** nếu tất cả test của REQ-ORDER-02 xanh nhưng tỷ lệ tìm đúng đơn vẫn thấp, phải kiểm tra lại **luồng sử dụng, chất lượng dữ liệu, quy trình xác minh, mục tiêu và giả định**, thay vì chỉ viết thêm test cho cùng một thao tác đầu vào.

## 8. Kiểm thử theo hai góc nhìn cho chức năng được cải tiến

Khi có yêu cầu mới, nhóm cần cả **verification** cho đặc tả mới và **validation** cho nhiệm vụ ban đầu. Hai loại bằng chứng đóng góp khác nhau:

### 8.1. Test case để xác minh hiện thực

| Test ID | Cấp độ | Điều kiện / dữ liệu | Kết quả mong đợi |
| --- | --- | --- | --- |
| VT-01 | Unit | Mã `DH-1001` tồn tại trong danh sách đã lọc quyền | Trả đúng đơn `DH-1001` |
| VT-02 | Unit | Mã không tồn tại | Không trả đơn khác |
| VT-03 | Unit | Số điện thoại biểu diễn với các định dạng được hỗ trợ | Chuẩn hóa nhất quán, không trộn lẫn các số khác nhau |
| VT-04 | Integration/API | Nhân viên đủ quyền, khách đã xác minh, một đơn phù hợp | Trả đúng dữ liệu trong phạm vi cho phép |
| VT-05 | Integration/API | Cùng số liên quan hai đơn khác nhau | Trả danh sách phù hợp; không chọn sai một đơn |
| VT-06 | Security/API | Nhân viên không đủ quyền / thiếu xác minh | Từ chối theo hợp đồng; không rò rỉ thông tin |
| VT-07 | Integration | Đơn vừa đổi trạng thái, hệ thống có cache | Trạng thái đáp ứng quy tắc cập nhật/nhất quán đã thống nhất |
| VT-08 | System/E2E | Khách có nhiều đơn; nhân viên thực hiện các bước tra cứu | UI/API cho phép chọn đúng đơn và hiển thị trạng thái đã xác nhận |
| VT-09 | Non-functional | Dữ liệu lớn và lưu lượng được xác định trong yêu cầu hiệu năng | Thời gian phản hồi nằm trong giới hạn chấp nhận, không rò rỉ thông tin |

**Dữ liệu test** cần có mã hợp lệ/không hợp lệ, đơn mới/đã giao/đã hủy, một khách nhiều đơn, số khác nhau chỉ khác vài chữ số, số ở định dạng có mã quốc gia, người dùng đủ và không đủ quyền, môi trường có cache và dữ liệu cập nhật.

Đối với dữ liệu cá nhân, nên dùng **dữ liệu giả lập/đã ẩn danh**; không tự copy danh sách khách thật vào bộ test. Phép thử về phân quyền phải đối chiếu hành vi ở API hoặc tầng dữ liệu, không chỉ dựa vào nút bấm bị ẩn trong giao diện.

### 8.2. Kịch bản xác nhận tính phù hợp

| Kịch bản người dùng | Công việc cần hoàn thành | Bằng chứng validation |
| --- | --- | --- |
| Khách có mã đơn | Tra cứu trạng thái và trả lời khách | Đúng đơn, đúng trạng thái, thời gian, thao tác thực tế |
| Khách chỉ có số điện thoại sau xác minh | Tìm đúng đơn khách đang hỏi | Tỷ lệ hoàn thành, thời gian, bước chuyển tuyến hoặc cách xử lý thay thế |
| Một số liên quan nhiều đơn | Xác định đúng đơn mà không đoán | Số lần nhầm đơn, khả năng phân biệt và mức tự tin |
| Không thể xác minh danh tính | Bảo vệ thông tin và hướng dẫn bước an toàn | Không tiết lộ dữ liệu; nhân viên hiểu quy trình tiếp theo |
| Nhân viên mới sử dụng hệ thống | Tự hoàn thành tác vụ bằng hướng dẫn/thiết kế hiện có | Tỷ lệ cần hỗ trợ, lỗi thao tác, khả năng tiếp cận |
| Giờ cao điểm nhiều yêu cầu | Duy trì quy trình xử lý và phản hồi hữu ích | Hoàn thành nhiệm vụ dưới tải đại diện, gián đoạn hoặc thao tác thủ công phát sinh |

Hai bảng không thể thay thế nhau. **VT-05 pass** chứng minh phần mềm trả danh sách theo quy tắc; **người dùng chọn sai đơn trong thử nghiệm** có thể cho thấy thông tin hiển thị chưa đủ phân biệt. Trường hợp này cần phân tích thiết kế và yêu cầu hiển thị, dù API không có defect.

### 8.3. Kiểm thử thủ công và tự động nên chia vai như thế nào?

- **Tự động hóa** phép đối chiếu lặp lại và xác định được: tìm mã, chuẩn hóa dữ liệu, phân quyền, trường hợp một/nhiều kết quả, trạng thái API, hồi quy sau sửa và ràng buộc bảo mật có thể kiểm tra.
- **Kiểm thử thủ công có mục tiêu** những việc cần quan sát hành vi: nhân viên có hiểu thông báo không, có phân biệt được hai đơn không, bước xác minh có rõ và khả thi không, một cuộc gọi với nhiều yêu cầu có dễ gây nhầm lẫn không.
- **Kết hợp ở cấp hệ thống:** dùng automation để chuẩn bị dữ liệu và chạy kiểm tra kỹ thuật; dùng người dùng đại diện để quan sát tính hoàn thành nhiệm vụ. Có thể tự động đo thời gian nhưng phải bảo đảm số đo có ý nghĩa và không khuyến khích bỏ bước bảo mật.

Không có cơ sở để kết luận “validation luôn thủ công” hoặc “verification luôn tự động”. Mục đích, oracle và mức độ đại diện cho sử dụng thật quan trọng hơn loại công cụ.

## 9. Chuẩn bị môi trường và dữ liệu để kết luận có giá trị

Những bài kiểm tra “đúng đặc tả nhưng sai nhu cầu” thường bị ảnh hưởng mạnh bởi cách chuẩn bị dữ liệu và bối cảnh:

1. **Định danh phiên bản:** ghi commit/build, phiên bản API, cấu hình feature flag và môi trường. Kết quả test ở bản cũ không mặc nhiên áp dụng cho bản mới.
2. **Dữ liệu đại diện:** chuẩn bị đơn có nhiều trạng thái, khách có một/nhiều đơn, đơn gần giống nhau và tình huống không tìm thấy; giữ dữ liệu nhất quán giữa các lần thử.
3. **Vai trò và quyền hạn:** tạo nhân viên được phép và không được phép, trạng thái xác minh đã/ chưa hoàn thành, các tổ chức/nhóm có phạm vi dữ liệu khác nhau.
4. **Đường đi thực tế:** thử bằng màn hình hoặc công cụ mà nhân viên thực sự dùng, với luồng cuộc gọi và mức gián đoạn đại diện.
5. **Phụ thuộc:** kết nối tới dịch vụ đơn hàng, cập nhật trạng thái, cache và đồng bộ dữ liệu; khi mô phỏng phải ghi rõ điều nào chưa được kiểm tra với phụ thuộc thật.
6. **Điều kiện vận hành:** mạng chậm, tải cao, môi trường trình duyệt và thiết bị phù hợp với công việc; thêm kiểm thử khả năng tiếp cận khi nhóm người dùng yêu cầu.
7. **Bảo vệ dữ liệu:** dữ liệu thử được tạo hợp lệ, phân quyền thu thập log và công cụ nghiên cứu, tránh rò rỉ thông tin thật trong ảnh chụp hoặc báo cáo.

Ví dụ, một buổi usability test cho nhân viên với **mỗi số chỉ có đúng một đơn** có thể cho kết quả tốt, nhưng không chứng minh sản phẩm giải quyết được thực tế “một khách có nhiều đơn”. Nếu tỷ lệ ca nhiều đơn cao, cần chủ động đưa trường hợp đó vào bộ nhiệm vụ.

## 10. Nhận diện đúng loại vấn đề: defect hay khoảng trống nhu cầu?

Khi người dùng nói “tính năng không dùng được”, không nên vội gắn nhãn **bug** cho mọi phản hồi; cũng không nên từ chối vì “đã đúng tài liệu”.

| Tình huống | Phân loại làm việc ban đầu | Hành động phù hợp |
| --- | --- | --- |
| REQ-ORDER-01 quy định tìm theo mã, nhập mã đúng nhưng hiện sai đơn | **Defect / failure so với đặc tả** | Tái hiện, ghi defect, sửa và kiểm thử hồi quy |
| REQ-ORDER-01 hoạt động đúng, khách chỉ có số điện thoại nên nhân viên không tìm được đơn | **Khoảng trống nhu cầu / thiếu phạm vi yêu cầu** | Nghiên cứu nhu cầu, đề xuất khả năng mới, đánh giá quyền và ưu tiên sản phẩm |
| Đặc tả ghi “tìm kiếm nhanh” nhưng không định nghĩa dữ liệu, ngữ cảnh, ngưỡng thời gian | **Yêu cầu chưa đủ kiểm chứng** | Làm rõ tiêu chí trước khi kết luận pass/fail |
| Hệ thống tìm đúng nhưng hiện đơn của khách khác cho nhân viên không đủ quyền | **Lỗi bảo mật hoặc vi phạm yêu cầu/ràng buộc**, dù tiện cho tìm kiếm | Điều tra khẩn theo mức tác động; không đánh đổi bảo mật lấy tỷ lệ hoàn thành |
| Sau khi bổ sung tìm theo số, nhân viên vẫn chọn nhầm trong danh sách nhiều đơn | **Có thể là khoảng trống thiết kế, yêu cầu hoặc defect** | Đối chiếu tiêu chí chấp nhận, quan sát hành vi và nguyên nhân trước khi phân loại |
| Nhu cầu thay đổi do quy trình hỗ trợ mới | **Thay đổi bối cảnh / yêu cầu** | Cập nhật mục tiêu, đặc tả, kiểm thử và tài liệu |

**Một lỗi thực tế có thể dẫn tới nhiều vé công việc khác nhau**: sửa defect hiện có, bổ sung user story, cải thiện thiết kế, điều chỉnh quy trình hỗ trợ, thay đổi dữ liệu hoặc đào tạo. Điều cần giữ nhất quán là **bằng chứng và lý do của quyết định**.

### 10.1. Viết báo cáo có khả năng hành động

Đối với sự cố “khách không có mã đơn”, một báo cáo nghiên cứu/đề xuất nên có:

- **Vấn đề người dùng:** trong cuộc gọi, khách thường không có sẵn mã; nhân viên phải chuyển bước và kéo dài thời gian tra cứu.
- **Phạm vi quan sát:** số lượng ca được ghi nhận, nhóm nhân viên, kênh hỗ trợ, khoảng thời gian và điều kiện nghiên cứu.
- **Tác động:** công việc không hoàn thành, thời gian tăng, số lần chuyển tuyến, khả năng chọn nhầm đơn.
- **Bằng chứng:** kịch bản, kết quả thử nhiệm vụ, trích dẫn phản hồi đã được phép dùng và số đo có phương pháp rõ.
- **Đề xuất và rủi ro:** các phương án tra cứu, điều kiện xác minh danh tính, quyền và dữ liệu; điều nào cần nghiên cứu thêm.
- **Tiêu chí chấp nhận thành công:** cả verification và validation, người chịu trách nhiệm xác nhận.

Không nên viết “Code tìm theo mã bị bug vì không tìm được khi chỉ nhập số điện thoại” nếu **tìm theo số chưa nằm trong hợp đồng chức năng**. Cách diễn đạt ấy dẫn tới sửa một phần mềm đang hoạt động đúng mục tiêu đã đặc tả mà không làm rõ mục tiêu mới.

## 11. Đánh giá mức bao phủ theo rủi ro, không chỉ theo số lượng test

Đối với chức năng tra cứu đơn hàng, rủi ro có thể được phân tích theo **tác động nếu xảy ra** và **khả năng gặp trong bối cảnh sử dụng**. Dưới đây là ví dụ định tính, phải hiệu chỉnh bằng dữ liệu dự án thật.

| Rủi ro | Hệ quả | Hoạt động ưu tiên |
| --- | --- | --- |
| Tra cứu đúng mã nhưng hiện **sai đơn** | Trả sai thông tin, nhầm xử lý đơn | Unit/API/integration test dữ liệu tương tự; hậu điều kiện chính xác |
| Không tìm được đơn khi khách thiếu mã | Tăng thời gian cuộc gọi, chuyển tuyến, khách không được hỗ trợ | Validation theo nhiệm vụ; đo tỷ lệ và thời gian hoàn thành |
| Tìm bằng số nhưng mở đơn của khách khác | Rò rỉ dữ liệu, tổn hại khách hàng | Đánh giá phân quyền, xác minh danh tính, kiểm thử truy cập trái phép |
| Một số liên quan nhiều đơn | Chọn nhầm hoặc báo trạng thái của đơn khác | Test danh sách nhiều kết quả; usability test cách phân biệt |
| Trạng thái đơn từ cache đã cũ | Cung cấp thông tin sai trong cuộc gọi | Integration test độ mới dữ liệu theo yêu cầu; kiểm tra quy trình thông báo |
| Dịch vụ chậm vào giờ cao điểm | Không hoàn thành kịp thời nhiệm vụ | Performance test có tải đại diện; task test trong điều kiện thực tế |

Một báo cáo “**100% test pass**” vẫn có thể bỏ qua toàn bộ kịch bản khách không có mã. Tương tự, **code coverage cao** không chứng minh nhân viên tìm đúng đơn hoặc không chọn nhầm kết quả. Nên nhìn nhiều chiều:

| Thước đo | Cung cấp thông tin gì? | Giới hạn |
| --- | --- | --- |
| **Requirement coverage** | Những yêu cầu nào đã có hoạt động kiểm thử liên kết | Nếu yêu cầu thiếu nhu cầu chính, bao phủ 100% vẫn thiếu giá trị |
| **Code/branch coverage** | Vùng mã hoặc nhánh nào đã được thực thi | Không chứng minh oracle đúng, tình huống nghiệp vụ đầy đủ |
| **Test pass rate** | Kết quả của tập test đã chạy trên phiên bản/môi trường cụ thể | Không đánh giá các tình huống chưa thiết kế |
| **Task success rate** | Tỷ lệ hoàn thành **đúng nhiệm vụ** trong bài thử đã xác định | Phụ thuộc đại diện mẫu, cách xây nhiệm vụ và định nghĩa thành công |
| **Thời gian hoàn thành** | Hiệu quả thao tác trong bối cảnh đã đo | Có thể bị “cải thiện” bằng cách bỏ bước kiểm soát an toàn |
| **Risk coverage** | Mức độ đã tạo bằng chứng cho các kịch bản có tác động lớn | Không thể bảo đảm không tồn tại rủi ro chưa biết |

Một nhóm thực hành tốt cần ghi **kịch bản nào chưa được thử**, **giả định nào chưa xác nhận**, **defect nào còn mở** và **ai chấp nhận rủi ro**. Tỷ lệ kiểm thử là thông tin hỗ trợ quyết định, không phải giấy chứng nhận tuyệt đối rằng sản phẩm hữu ích.

## 12. Từ thiết kế đến quyết định bàn giao

Một quy trình thực tế có thể dùng các cổng kiểm tra sau:

| Thời điểm | Xác minh điều gì? | Xác nhận điều gì? |
| --- | --- | --- |
| **Trước khi chốt giải pháp** | Yêu cầu có nhất quán, rõ thuật ngữ, đủ điều kiện chấp nhận không? | Vấn đề, nhóm người dùng và giả định đã có bằng chứng phù hợp chưa? |
| **Khi có nguyên mẫu** | Các bước, thông tin và luồng cơ bản có khớp thiết kế không? | Người dùng đại diện có hiểu và hoàn thành nhiệm vụ không? |
| **Khi code hoàn thành** | Unit, API, integration, security, system tests có chứng minh đặc tả không? | Kịch bản thực tế có tiếp tục khả thi với giải pháp đang hình thành không? |
| **Trước phát hành** | Các yêu cầu quan trọng đạt trên đúng artifact/build? Defect còn mở ở mức nào? | Các nhiệm vụ rủi ro cao đủ kết quả nghiên cứu/UAT/pilot? Có phương án khi người dùng thiếu thông tin? |
| **Sau phát hành** | Hệ thống có hoạt động đúng hợp đồng và SLO đã định? | Tác vụ có được hoàn thành ổn định? Phản hồi nào cho thấy nhu cầu thay đổi? |

Quyết định bàn giao phải nêu rõ **phạm vi sản phẩm thực sự đáp ứng**. Ví dụ: nhóm có thể chủ động phát hành một phiên bản đầu tiên **chỉ hỗ trợ tra cứu khi có mã đơn**, nếu đó là phạm vi được người chịu trách nhiệm sản phẩm chấp nhận và người dùng được hướng dẫn cách xử lý trường hợp khác. Nhưng không nên báo cáo rằng phiên bản ấy đã “giảm thời gian tra cứu mọi ca hỗ trợ” nếu chưa có bằng chứng.

### 12.1. Một checklist “sẵn sàng phát hành” ở mức tính năng

- [ ] Đã xác định rõ **người dùng mục tiêu**, **công việc cần hoàn thành** và **ngữ cảnh**.
- [ ] Các yêu cầu và tiêu chí chấp nhận quan trọng có ID và có thể kiểm chứng.
- [ ] Test chức năng, ngoại lệ, phân quyền, hiệu năng thích hợp đã chạy trên đúng phiên bản dự kiến bàn giao.
- [ ] Đã kiểm tra ít nhất các kịch bản người dùng có rủi ro cao; biết tỷ lệ hoàn thành và giới hạn nghiên cứu.
- [ ] Các tình huống nhiều đơn, thiếu thông tin, không được phép truy cập có hành vi an toàn đã thống nhất.
- [ ] Test pass/fail, defect, giới hạn môi trường và rủi ro còn lại có bằng chứng.
- [ ] Release notes, hướng dẫn nhân viên và cách hỗ trợ người dùng phản ánh đúng năng lực sản phẩm.
- [ ] Có cách tiếp nhận phản hồi và đo lường tác động sau phát hành theo chính sách dữ liệu.

## 13. Quy trình kết hợp verification và validation có thể áp dụng ngay

Có thể thực hành theo chu trình sau cho mỗi tính năng:

```mermaid
flowchart LR
    A["Hiểu nhiệm vụ và bối cảnh người dùng"] --> B["Phát biểu giả định, mục tiêu, rủi ro"]
    B --> C["Thiết kế giải pháp & tiêu chí chấp nhận"]
    C --> D["Review, lập trình, test theo đặc tả (verification)"]
    D --> E["Đánh giá nhiệm vụ với người dùng (validation)"]
    E --> F{"Cả hai nhóm bằng chứng đủ cho phạm vi?"}
    F -->|"Chưa"| G["Phân tích defect, khoảng trống yêu cầu hoặc giả định"]
    G --> B
    F -->|"Đủ, rủi ro được chấp nhận"| H["Bàn giao bản cụ thể và giám sát"]
    H --> I["Phản hồi sử dụng, thay đổi bối cảnh"]
    I --> A
```

Diễn giải thành các bước hành động:

1. **Mô tả vấn đề trước giải pháp:** “Nhân viên cần tìm đúng đơn khi nhận cuộc gọi” rõ hơn mục tiêu “xây nút tìm kiếm”.
2. **Xác định ai và khi nào:** biết những dữ liệu mà nhân viên thường có, những quyền họ được cấp và tình huống có thể thất bại.
3. **Đặt giả thuyết và tiêu chí thành công:** chẳng hạn giảm thời gian tìm đúng đơn, nhưng không giảm bước xác minh danh tính.
4. **Thiết kế yêu cầu có thể kiểm chứng:** hành vi, dữ liệu vào, đầu ra, điều kiện biên, lỗi, quyền và hiệu năng.
5. **Thực hiện verification liên tục:** review, unit/integration/system testing, bảo mật, hồi quy, ghi bằng chứng theo build.
6. **Làm validation bằng công việc đại diện:** thử nguyên mẫu, task test, UAT/pilot; vừa đo số liệu vừa quan sát lý do chưa thành công.
7. **Xử lý kết quả đúng loại:** có defect thì sửa hiện thực; có khoảng trống nhu cầu thì sửa yêu cầu/giải pháp; có giả định chưa đủ bằng chứng thì nghiên cứu bổ sung.
8. **Bàn giao và học tiếp:** công bố giới hạn phạm vi, theo dõi rủi ro và phản hồi; đánh giá lại nếu bối cảnh thay đổi.

## 14. Bài tập tự đánh giá và đáp án gợi ý

### Bài tập 1 — Chọn đúng câu hỏi kiểm thử

Một nhóm xây chức năng “Xuất báo cáo CSV”. Test xác nhận mỗi dòng có đủ cột, mã hóa và dấu phân cách đúng theo đặc tả. Nhưng kế toán không nhập được tệp vào quy trình đối soát hiện tại nếu không chỉnh sửa thủ công.

**Câu hỏi:** Phần nào thuộc verification? Phần nào thuộc validation? Có nhất thiết có defect trong hàm tạo CSV không?

**Gợi ý:** Test cấu trúc tệp đối chiếu đặc tả là verification. Kiểm tra kế toán có hoàn thành đối soát với tệp đó không là validation. Nếu hàm tạo đúng định dạng đã yêu cầu, có thể **không có defect trong hàm**; cần xem lại nhu cầu tích hợp, đặc tả đầu ra và dữ liệu thực tế. Nếu đặc tả vốn yêu cầu định dạng hệ thống kế toán nhận được mà mã vi phạm, đó lại là defect cần sửa.

### Bài tập 2 — Nâng cấp tiêu chí chấp nhận

Yêu cầu hiện tại: “Nhân viên phải tìm kiếm đơn hàng nhanh và dễ dùng.”

**Câu hỏi:** Hãy viết hai tiêu chí chấp nhận chức năng, một tiêu chí bảo mật và một tiêu chí validation.

**Đáp án tham khảo:**

- Chức năng: “Khi nhập mã đơn tồn tại, nhân viên có quyền xem được đúng mã và trạng thái.”
- Chức năng: “Khi số điện thoại đã xác minh liên kết nhiều đơn, hiển thị danh sách phù hợp và cho phép chọn đơn; không tự mở một đơn bất kỳ.”
- Bảo mật: “Vai trò không được phép hoặc chưa hoàn thành bước xác minh không được nhận dữ liệu đơn ngoài quyền.”
- Validation: “Trong bài thử với tác vụ khách không có mã, tỷ lệ nhân viên tìm đúng đơn đạt ngưỡng đã được chủ sản phẩm thống nhất trước khi thử, đồng thời không vi phạm quy trình xác minh.”

Chỉ số thời gian và ngưỡng cụ thể cần được định nghĩa từ bối cảnh và mức rủi ro, không tự chọn rồi coi là chuẩn chung.

### Bài tập 3 — Đọc kết quả kiểm thử

Phiên bản A có 100% test pass và 93% branch coverage. Trong 12 nhiệm vụ tìm đơn bằng số điện thoại ở buổi quan sát, chỉ 2 nhiệm vụ thành công; nhân viên thường phải tìm mã qua công cụ khác.

**Câu hỏi:** Có thể kết luận gì, chưa thể kết luận gì, và nên làm gì tiếp theo?

**Đáp án tham khảo:** Có bằng chứng rằng những test đã chạy đạt trên phiên bản/môi trường cụ thể, nhưng phần lớn **nhiệm vụ trong mẫu nghiên cứu** chưa được giải quyết. Không thể kết luận tỷ lệ thành công của toàn bộ người dùng là 16,7%, cũng không nên kết luận thuật toán tìm theo mã bị bug khi đặc tả không yêu cầu tìm theo số. Nên xem lại giả định người dùng có mã, đánh giá giải pháp thay thế và an toàn dữ liệu, bổ sung tiêu chí chấp nhận, rồi thực hiện cả verification và validation cho phiên bản cải tiến.

### Bài tập 4 — Giải quyết xung đột giữa tiện lợi và bảo mật

Một đề xuất muốn cho phép **bất cứ ai** nhập số điện thoại để xem tất cả đơn của số đó vì sẽ dễ tìm hơn.

**Câu hỏi:** Vì sao đây chưa phải một giải pháp phù hợp dù có thể tăng task success? Hãy nêu phương án đánh giá tiếp theo.

**Đáp án tham khảo:** Tra cứu mở có thể làm lộ thông tin khách hàng cho người không có quyền; thành công về tốc độ không bù được rủi ro đó. Cần đánh giá mô hình quyền, quy trình xác minh, cách xử lý nhiều đơn, phương án định danh khác và yêu cầu dữ liệu liên quan. Giải pháp được chọn phải **giúp hoàn thành nhiệm vụ hợp lệ** đồng thời **giữ các ràng buộc bảo vệ dữ liệu**.

### Bài tập 5 — Phân loại thông tin nhận được

Đánh dấu trường hợp là **defect**, **khoảng trống nhu cầu** hoặc **chưa đủ thông tin**:

| Quan sát | Phân loại gợi ý | Lý do |
| --- | --- | --- |
| Nhập `DH-1001` nhưng hệ thống hiện `DH-1002`, trái REQ-ORDER-01 | Defect | Hiện thực không đáp ứng đặc tả |
| Nhập `DH-1001` và ra đúng đơn, nhưng người dùng không biết mã | Khoảng trống nhu cầu | Chức năng hiện có không bao phủ tác vụ thực |
| Nhân viên nói “chậm” nhưng không có ngưỡng, dữ liệu đo hoặc mô tả bối cảnh | Chưa đủ thông tin | Cần xác định yêu cầu hiệu năng và cách đo phù hợp |
| Test API đạt, nhưng dữ liệu trả về có thể thuộc khách khác | Chưa đủ thông tin để kết luận nguyên nhân, cần điều tra nguy cơ bảo mật | Phải xác minh quy tắc quyền, dữ liệu test và hành vi thực trước khi phân loại chính thức |

---

## Ghi nhớ

**Verification** tạo bằng chứng rằng hiện vật/sản phẩm đáp ứng những yêu cầu, tiêu chí và tiêu chuẩn đã được xác định. **Validation** tạo bằng chứng rằng giải pháp **phù hợp với nhu cầu và mục đích sử dụng của người dùng trong bối cảnh dự kiến**. Hai hoạt động bổ sung cho nhau: nếu đặc tả bỏ sót tình huống quan trọng, mã và test hoàn toàn có thể “đúng” theo đặc tả mà sản phẩm vẫn không giúp người dùng đạt mục tiêu.

Khi gặp tình huống ấy, đừng chỉ hỏi **“Test có pass không?”**. Hãy hỏi thêm **“Test được thiết kế từ nhu cầu nào?”**, **“Người dùng thực sự có gì khi bắt đầu công việc?”**, **“Họ có hoàn thành đúng và an toàn không?”**, **“Bằng chứng áp dụng cho phiên bản, môi trường và nhóm người dùng nào?”**. Chính chuỗi câu hỏi này giúp chuyển kiểm thử từ hoạt động phát hiện sai khác kỹ thuật thành một phần của quá trình xây dựng sản phẩm có ích.
