# Kết hợp các cấp độ để bổ sung bằng chứng cho cùng một yêu cầu

> **Chương: Cấp độ và phạm vi** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> Một yêu cầu quan trọng thường chứa nhiều rủi ro nằm ở những phần khác nhau của hệ thống. Unit test có thể xác minh một phép tính; integration test có thể phát hiện lỗi trao đổi dữ liệu; system test có thể kiểm tra luồng xuyên ứng dụng; acceptance test có thể xác nhận người dùng hoàn thành công việc. Không cấp độ nào tự mình chứng minh mọi khía cạnh. Bài học này hướng dẫn **phân rã một yêu cầu thành các tuyên bố có thể kiểm chứng, chọn cấp độ phù hợp cho từng rủi ro và kết hợp kết quả thành một bức tranh bằng chứng nhất quán**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao một yêu cầu có thể cần bằng chứng từ nhiều cấp độ kiểm thử.
2. Phân biệt việc **bổ sung bằng chứng** với việc lặp lại cùng một test ở nhiều cấp mà không tạo thêm giá trị.
3. Phân rã yêu cầu thành quy tắc, điều kiện, tương tác, hậu điều kiện và mục tiêu sử dụng.
4. Lập ma trận liên kết giữa requirement, risk, test level, test case, test data và evidence.
5. Chọn unit/component, component integration, system integration, system và acceptance testing theo vị trí rủi ro.
6. Thiết kế ví dụ kiểm thử xuyên cấp cho một yêu cầu nghiệp vụ có trạng thái, dữ liệu và phụ thuộc.
7. Tổng hợp kết quả pass/fail/blocked và giới hạn để hỗ trợ quyết định bàn giao.

## 2. Vì sao một yêu cầu cần bằng chứng ở nhiều cấp?

Hãy xét yêu cầu giả định:

> **REQ-STOCK-01:** Khi người mua xác nhận đơn, hệ thống chỉ được xác nhận đơn nếu có thể giữ đủ số lượng hàng. Việc kiểm tra và giữ hàng phải bảo đảm hai yêu cầu đặt đồng thời không cùng lấy vượt số lượng còn lại. Nếu không đủ hàng, đơn không được xác nhận và người mua nhận được thông tin phù hợp.

Yêu cầu này chứa nhiều khẳng định:

- Số lượng cần giữ phải được kiểm tra đúng.
- Quy tắc giữ hàng phải được thực thi với dữ liệu tồn kho.
- Hai yêu cầu đồng thời không được cùng đọc một trạng thái cũ rồi giữ vượt tồn.
- Khi giữ hàng thất bại, trạng thái đơn phải nhất quán.
- Giao diện và thông báo phải phản ánh đúng kết quả.
- Người mua cần hiểu vì sao không thể đặt số lượng yêu cầu.

Một unit test cho hàm so sánh số lượng có thể chứng minh logic so sánh ở một số đầu vào. Nhưng nó không chứng minh transaction trong cơ sở dữ liệu ngăn được tranh chấp, cũng không chứng minh Order Service nhận đúng phản hồi của Inventory Service hoặc UI hiển thị đúng thông tin.

Do đó, cần xem mỗi cấp độ như một **nguồn bằng chứng cho một phần của yêu cầu**. Kết hợp các nguồn giúp tăng độ tin cậy khi chúng kiểm tra các ranh giới và rủi ro khác nhau.

### 2.1. Bằng chứng bổ sung khác với lặp lại

Giả sử cùng một kịch bản “tồn kho không đủ” được kiểm tra ở bốn cấp:

| Cấp độ | Câu hỏi cần trả lời | Bằng chứng bổ sung |
| --- | --- | --- |
| Unit | Hàm quyết định có từ chối khi số lượng yêu cầu lớn hơn số lượng có thể giữ không? | Đúng/sai của logic ở các giá trị biên |
| Component integration | Inventory Service có đọc và cập nhật tồn kho đúng, an toàn khi transaction không thành công không? | Trạng thái dữ liệu và kết quả giao dịch |
| System | Order Service có xử lý phản hồi hết hàng đúng, không xác nhận đơn và không thu tiền không? | Trạng thái xuyên các thành phần của ứng dụng |
| Acceptance | Người mua có hiểu kết quả và biết cách chọn số lượng khác hoặc xử lý tiếp không? | Hoàn thành nhiệm vụ, thông báo và phản hồi người dùng |

Nếu bốn test chỉ kiểm tra cùng một giá trị trả về của cùng một hàm, chúng có thể trùng lặp mà không tăng bằng chứng. Nếu mỗi test kiểm tra một rủi ro ở ranh giới khác nhau, chúng bổ sung cho nhau.

**Nguyên tắc:** không chọn cấp độ chỉ vì tên cấp độ có trong quy trình. Hãy bắt đầu từ **điều cần chứng minh**, xác định nơi lỗi có thể phát sinh và chọn cách quan sát có khả năng phát hiện lỗi đó.

## 3. Phân rã yêu cầu trước khi chọn cấp độ

Trước khi viết test, hãy tách yêu cầu lớn thành các tuyên bố nhỏ hơn có thể đối chiếu. Việc phân rã không nhằm tạo thật nhiều test; nó giúp nhận diện các khía cạnh khác nhau của cùng một hành vi.

Với REQ-STOCK-01, có thể phân rã như sau:

| Claim ID | Tuyên bố cần đúng | Câu hỏi kiểm chứng |
| --- | --- | --- |
| C-01 | Số lượng yêu cầu phải là số nguyên dương trong phạm vi cho phép | Giá trị 0, âm, thập phân hoặc vượt giới hạn được xử lý thế nào? |
| C-02 | Không giữ số lượng vượt lượng có thể bán | Khi yêu cầu bằng, thấp hơn hoặc cao hơn tồn khả dụng thì kết quả ra sao? |
| C-03 | Việc giữ hàng phải nhất quán dưới truy cập đồng thời | Hai request cùng tranh một số lượng cuối cùng có thể cùng thành công không? |
| C-04 | Đơn chỉ được xác nhận sau khi giữ hàng thành công | Nếu giữ hàng thất bại hoặc timeout, trạng thái đơn là gì? |
| C-05 | Thao tác lặp không tạo giữ hàng/đơn trùng ngoài chính sách | Retry cùng request có tạo thêm tác động không? |
| C-06 | Người mua nhìn thấy kết quả phù hợp | UI có hiển thị đúng số lượng và hướng xử lý tiếp theo không? |

Các claim trên là cách phân tích yêu cầu để lập kế hoạch. Nếu yêu cầu gốc chưa định nghĩa giới hạn số lượng, chính sách retry hoặc cách xử lý timeout, cần làm rõ trước khi dùng chúng làm expected result chính thức.

### 3.1. Nhận diện rủi ro theo từng claim

Một claim có thể liên quan nhiều loại lỗi:

- **Logic:** dùng sai toán tử, nhầm số lượng yêu cầu với số lượng có thể bán.
- **Dữ liệu:** tồn kho đọc từ cache cũ hoặc cập nhật sai kho/biến thể.
- **Tích hợp:** Order Service hiểu sai mã phản hồi từ Inventory Service.
- **Trạng thái:** đơn chuyển sang CONFIRMED trước khi giữ hàng hoàn tất.
- **Tương tranh:** hai request cùng giữ một lượng tồn.
- **Retry và timeout:** request gửi lại tạo thêm đơn hoặc giữ hàng trùng.
- **Trải nghiệm:** thông báo không giải thích được vì sao không đặt được hàng.

Không phải mọi rủi ro đều cần một test ở tất cả các cấp. Ví dụ, một lỗi hiển thị thông báo có thể cần system/UI test và acceptance test, nhưng không cần unit test cho mọi câu chữ nếu nội dung được quản lý bằng cấu hình. Ngược lại, lỗi phép tính có thể được phát hiện nhanh ở unit test và được kiểm tra thêm tại API để xác nhận dữ liệu truyền đúng.

## 4. Chọn cấp độ theo nơi rủi ro có thể phát sinh

### 4.1. Unit / Component Testing

**Đối tượng:** logic nhỏ hoặc một component được cô lập theo ranh giới đã chọn.

**Dùng khi cần bằng chứng về:**

- Quy tắc tính toán, điều kiện, phân nhánh và giá trị biên.
- Xử lý dữ liệu sai hoặc trạng thái không hợp lệ.
- Hàm chuyển trạng thái và bất biến cục bộ.
- Logic retry/idempotency ở phạm vi component nếu có thể cô lập.

**Ví dụ với REQ-STOCK-01:** hàm quyết định có thể giữ hàng hay không được kiểm tra với số lượng yêu cầu nhỏ hơn, bằng và lớn hơn lượng khả dụng.

Unit test nên nhanh, có dữ liệu xác định và oracle rõ. Nó không chứng minh transaction thật, khóa dữ liệu, cache, hàng đợi hoặc hành vi nhiều instance nếu các phần đó không tham gia test.

### 4.2. Component Integration Testing

**Đối tượng:** tương tác giữa các component/service trong phạm vi ứng dụng hoặc hệ thống đang được kiểm tra.

**Dùng khi cần bằng chứng về:**

- Contract, kiểu dữ liệu và mapping giữa các thành phần.
- Transaction, commit/rollback và cập nhật dữ liệu.
- Trạng thái trả về khi component phụ thuộc thành công hoặc thất bại.
- Xử lý lỗi, timeout, retry và sự kiện nội bộ.

**Ví dụ:** Order Service gửi yêu cầu giữ hàng tới Inventory Service. Test kiểm tra đúng product/variant ID, số lượng và kết quả trả về; khi giữ hàng thất bại, không tạo trạng thái đơn xác nhận.

Nếu Inventory Service được mock hoàn toàn, test chỉ chứng minh Order Service xử lý phản hồi giả lập đúng. Muốn kiểm tra cơ chế giữ hàng thực, cần test với component và kho dữ liệu tương ứng trong môi trường được kiểm soát.

### 4.3. System Integration Testing

**Đối tượng:** giao tiếp giữa hệ thống đang kiểm thử và hệ thống/dịch vụ bên ngoài hoặc một hệ thống độc lập.

**Dùng khi cần bằng chứng về:**

- Contract API hoặc event với hệ thống đối tác.
- Xác thực, chứng thư, quyền, rate limit và phiên bản.
- Callback, webhook, thông điệp lặp hoặc đến sai thứ tự.
- Timeout, retry, gián đoạn mạng và phục hồi giao tiếp.

**Ví dụ:** hệ thống bán hàng gửi yêu cầu giữ hàng tới dịch vụ kho do đơn vị khác vận hành, hoặc nhận cập nhật tồn kho từ hệ thống quản lý kho. Cần kiểm tra contract và hành vi khi dịch vụ ngoài chậm hoặc không sẵn sàng.

### 4.4. System Testing

**Đối tượng:** hệ thống hoàn chỉnh hoặc một hệ thống con được xác định, từ các điểm vào công khai tới kết quả quan sát được.

**Dùng khi cần bằng chứng về:**

- Luồng nghiệp vụ xuyên nhiều component.
- Tính nhất quán giữa UI, API và dữ liệu lưu.
- Trạng thái cuối, tác động phụ và xử lý lỗi.
- Các yêu cầu phi chức năng thuộc scope như hiệu năng, bảo mật hoặc khả năng phục hồi.

**Ví dụ:** người mua thêm hàng, xác nhận đơn, hệ thống giữ hàng, tạo đơn và hiển thị trạng thái. Test kiểm tra rằng khi tồn kho không đủ, đơn không được xác nhận và không phát sinh khoản thanh toán ngoài chính sách.

### 4.5. Acceptance Testing

**Đối tượng:** giải pháp trong bối cảnh sử dụng dự kiến, đối chiếu với nhu cầu và tiêu chí chấp nhận.

**Dùng khi cần bằng chứng về:**

- Người dùng có hoàn thành công việc thực tế không?
- Kết quả có đúng mục tiêu nghiệp vụ và chính sách không?
- Thông báo, quy trình thay thế và giới hạn có dễ hiểu không?
- Người dùng/nghiệp vụ có chấp nhận phạm vi bàn giao không?

**Ví dụ:** nhân viên bán hàng hoặc người mua đại diện thực hiện nhiệm vụ đặt hàng với số lượng vượt tồn. Họ cần nhận được kết quả chính xác và biết cách điều chỉnh số lượng hoặc chọn phương án khác.

Acceptance testing có thể dùng kịch bản thủ công hoặc tự động tùy mục tiêu; UAT không chỉ là buổi demo. Người dùng không cần xác minh nội bộ transaction hoặc khóa cơ sở dữ liệu, nhưng cần xác nhận tác vụ và kết quả có ý nghĩa với họ.

## 5. Ma trận bằng chứng cho một yêu cầu

Ma trận giúp tránh hai cực: chỉ có một test cấp thấp cho cả yêu cầu, hoặc lặp lại nguyên một test ở mọi cấp mà không tạo bằng chứng mới.

| Claim | Rủi ro | Cấp độ ưu tiên | Test ID ví dụ | Oracle/bằng chứng |
| --- | --- | --- | --- | --- |
| C-01: số lượng hợp lệ | Giá trị âm, 0, sai kiểu hoặc vượt giới hạn | Unit/API | UT-STOCK-01, API-STOCK-01 | Kết quả validation và mã lỗi theo contract |
| C-02: không vượt tồn | Sai phép so sánh hoặc số lượng tính toán | Unit + component integration | UT-STOCK-02, IT-STOCK-02 | Hàm quyết định và dữ liệu kho sau giao dịch |
| C-03: không vượt tồn dưới đồng thời | Race condition | Component integration/system | IT-STOCK-03, SYS-STOCK-03 | Tổng lượng giữ không vượt tồn khả dụng; chỉ số request thành công |
| C-04: chỉ xác nhận sau khi giữ thành công | Sai thứ tự trạng thái | Component integration + system | IT-ORDER-04, SYS-ORDER-04 | Trạng thái đơn, trạng thái giữ hàng và khoản thanh toán |
| C-05: retry không tạo tác động trùng | Idempotency sai | Unit + system integration | UT-IDEM-05, SIT-STOCK-05 | Một giao dịch logic, trạng thái nhất quán sau retry/callback |
| C-06: người mua hiểu kết quả | Thông báo sai hoặc thiếu hướng xử lý | System + acceptance | SYS-UI-06, AT-ORDER-06 | Nội dung hiển thị và khả năng hoàn thành nhiệm vụ |

Tên test ID là ví dụ minh họa. Dự án thật cần dùng quy ước ID và công cụ truy vết hiện hành.

### 5.1. Một claim có thể có nhiều test cùng cấp

Ví dụ C-02 cần test unit cho ba trường hợp:

- Yêu cầu ít hơn tồn khả dụng.
- Yêu cầu bằng tồn khả dụng.
- Yêu cầu nhiều hơn tồn khả dụng.

Sau đó có thể có integration test kiểm tra số lượng tồn được cập nhật đúng sau một lần giữ hàng. Đây là nhiều test ở một cấp nhưng kiểm tra các dữ liệu/khía cạnh khác nhau.

### 5.2. Một test có thể hỗ trợ nhiều claim

Một system test đặt hàng với callback lặp có thể đồng thời cung cấp bằng chứng cho:

- Không tạo đơn trùng.
- Không xác nhận thanh toán trùng.
- UI cuối cùng hiển thị một đơn với trạng thái phù hợp.

Tuy nhiên, khi báo coverage, không nên gắn test đó vào nhiều claim nếu nó chỉ quan sát một phần kết quả. Hãy ghi rõ **assertion nào** hỗ trợ **claim nào** và phần nào vẫn chưa được chứng minh.

## 6. Ví dụ xuyên cấp: giữ hàng trước khi xác nhận đơn

Giả sử tồn kho có thể bán của sản phẩm P là 5 đơn vị. Hai người mua cùng lúc đặt 4 đơn vị mỗi người. Yêu cầu là không được xác nhận tổng số lượng vượt quá 5.

### 6.1. Kịch bản và kết quả cần thống nhất

| Thành phần | Giá trị giả định |
| --- | --- |
| Product ID | P-100 |
| Tồn có thể bán ban đầu | 5 |
| Request A | Giữ 4 |
| Request B | Giữ 4 |
| Tổng số lượng yêu cầu | 8 |
| Bất biến nghiệp vụ | Tổng lượng giữ/đã cam kết không vượt 5 |

Nếu hai request chạy tuần tự, request đầu có thể giữ 4; request sau chỉ còn 1 nên bị từ chối. Nếu chúng chạy đồng thời và cả hai cùng đọc tồn 5 trước khi ghi, một hiện thực không an toàn có thể cho cả hai thành công. Kết quả đó vi phạm bất biến.

### 6.2. Bằng chứng ở unit level

Unit test kiểm tra quy tắc đơn giản của hàm quyết định:

```python
# stock_rules.py
def can_reserve(available: int, requested: int) -> bool:
    if available < 0 or requested <= 0:
        raise ValueError("Số lượng không hợp lệ")
    return requested <= available
```

```python
# test_stock_rules.py
import pytest
from stock_rules import can_reserve


@pytest.mark.parametrize(
    ("available", "requested", "expected"),
    [
        (5, 4, True),
        (5, 5, True),
        (5, 6, False),
        (0, 1, False),
    ],
)
def test_reservation_quantity_boundary(available, requested, expected):
    assert can_reserve(available, requested) is expected


def test_zero_requested_quantity_is_rejected():
    with pytest.raises(ValueError):
        can_reserve(5, 0)
```

**Bằng chứng thu được:** hàm trả kết quả đúng với các giá trị đã thử theo quy tắc được giả định.

**Chưa được chứng minh:** dữ liệu kho thật được cập nhật an toàn; hai request đồng thời không cùng giữ vượt tồn; đơn chỉ được xác nhận sau khi giữ thành công. Unit test không truy cập transaction hay nhiều request đồng thời.

### 6.3. Bằng chứng ở component integration level

Kiểm thử Inventory Service cùng kho dữ liệu trong môi trường tích hợp:

1. Thiết lập tồn khả dụng của P-100 là 5.
2. Gửi yêu cầu giữ 4.
3. Đọc lại trạng thái giữ và lượng khả dụng qua giao diện/contract được phép.
4. Xác nhận lượng giữ tăng 4 và lượng khả dụng giảm theo quy tắc.
5. Gửi yêu cầu giữ thêm 2.
6. Xác nhận yêu cầu thứ hai bị từ chối và dữ liệu không ở trạng thái cập nhật một phần.

**Bằng chứng thu được:** component phối hợp với persistence và transaction đúng trong kịch bản đã chạy.

**Chưa được chứng minh:** tranh chấp đồng thời trên nhiều worker/instance, hoặc hành vi của hệ thống đặt hàng hoàn chỉnh.

### 6.4. Bằng chứng ở system integration level

Giả sử Inventory Service thuộc một hệ thống kho riêng, được truy cập qua API:

- Kiểm tra request có đúng product ID, warehouse ID và quantity.
- Kiểm tra authentication/authorization và contract version.
- Kiểm tra response khi đủ hàng, hết hàng, timeout và rate limit.
- Kiểm tra request retry có idempotency key theo hợp đồng.
- Kiểm tra event hoặc callback cập nhật trạng thái có thể được nhận lặp.

**Bằng chứng thu được:** hai hệ thống giao tiếp đúng theo contract trong điều kiện được kiểm tra.

**Chưa được chứng minh:** toàn bộ luồng UI và nghiệp vụ mua hàng, hoặc các tình huống production chưa được mô phỏng.

### 6.5. Bằng chứng ở system level

Chạy toàn luồng mua hàng:

1. Người mua A và B mở trang sản phẩm khi hệ thống hiển thị còn 5 đơn vị.
2. Cả hai tạo đơn yêu cầu 4 đơn vị.
3. Hai request xác nhận được gửi gần như đồng thời.
4. Kiểm tra trạng thái đơn, lượng tồn, lượng giữ, giao dịch thanh toán và thông báo.

Kết quả mong đợi theo yêu cầu giả định:

- Không quá một request được xác nhận nếu chỉ có 5 đơn vị và cả hai đều yêu cầu 4.
- Tổng số lượng được giữ/đã cam kết không vượt 5.
- Request không thành công không để lại đơn CONFIRMED hoặc tác động thanh toán trái chính sách.
- UI của người mua nhận được trạng thái và hướng xử lý phù hợp.

**Bằng chứng thu được:** hành vi xuyên hệ thống trong môi trường, dữ liệu và lịch chạy đã xác định.

### 6.6. Bằng chứng ở acceptance level

Người dùng đại diện thực hiện nhiệm vụ:

> “Bạn muốn mua 4 sản phẩm P-100. Trong lúc bạn xác nhận, một người mua khác cũng đặt hàng. Hãy hoàn thành việc mua nếu còn đủ hàng; nếu không, xử lý theo hướng dẫn trên màn hình.”

Quan sát:

- Người dùng có hiểu vì sao số lượng không còn đủ không?
- Có thể giảm số lượng hoặc chọn phương án thay thế không?
- Có bị hiểu nhầm rằng đơn đã được xác nhận khi thực tế thất bại không?
- Thông tin về trạng thái thanh toán/đơn hàng có rõ không?

Acceptance test bổ sung bằng chứng về tính phù hợp của quy trình và thông tin. Nó không thay thế kiểm thử đồng thời kỹ thuật; một người dùng thực hiện một nhiệm vụ không thể tự chứng minh bất biến dưới nhiều request cùng lúc.

## 7. Đừng chỉ tăng số lượng: chọn assertion khác nhau ở mỗi cấp

Để các cấp bổ sung cho nhau, cần đặt **câu hỏi và oracle riêng**:

| Cấp độ | Assertion tiêu biểu | Không nên kết luận |
| --- | --- | --- |
| Unit | Hàm không cho requested lớn hơn available | Cơ sở dữ liệu không bị race condition |
| Component integration | Sau transaction, dữ liệu tồn và reservation nhất quán | API ngoài và UI hoạt động đúng |
| System integration | Contract với dịch vụ kho và retry/callback đúng | Người dùng hiểu kết quả nghiệp vụ |
| System | Đơn, tồn, thanh toán và UI nhất quán trong luồng hoàn chỉnh | Mọi người dùng đều chấp nhận quy trình |
| Acceptance | Người dùng hoàn thành nhiệm vụ và hiểu trạng thái | Cơ chế khóa/transaction nội bộ chắc chắn đúng |

Nếu cùng một assertion “API trả 409” được copy vào unit, integration và system test mà không kiểm tra thêm hậu điều kiện, các test có thể tạo cảm giác coverage cao nhưng vẫn bỏ sót lỗi. Mỗi test nên có lý do tồn tại và rủi ro riêng.

## 8. Kết hợp cấp độ trong chiến lược kiểm thử

### 8.1. Từ rủi ro tới cấp độ

Một cách lựa chọn thực tế:

1. Xác định rủi ro và hậu quả nếu xảy ra.
2. Xác định nơi lỗi có thể phát sinh: logic, contract, dữ liệu, cấu hình, tương tranh, luồng người dùng.
3. Chọn cấp độ có thể tạo bằng chứng trực tiếp nhất.
4. Xem có ranh giới nào chưa được kiểm tra không.
5. Bổ sung cấp khác khi nó kiểm tra một rủi ro hoặc hậu điều kiện mới.
6. Ghi rõ giới hạn của test double, sandbox và môi trường.

Ví dụ:

| Rủi ro | Cấp độ chính | Cấp bổ sung | Lý do |
| --- | --- | --- | --- |
| Sai toán tử so sánh tồn kho | Unit | API/service | Unit bắt lỗi logic; API xác minh dữ liệu đầu vào/đầu ra |
| Inventory Service cập nhật tồn sai | Component integration | System | Cần persistence thật; system kiểm tra tác động tới đơn |
| Dịch vụ kho timeout | System integration | System | Kiểm tra contract lỗi và phản ứng của luồng mua hàng |
| Hai request cùng giữ hàng | Component integration/system | Unit cho logic phụ trợ | Cần concurrency thật hoặc mô phỏng có kiểm soát |
| Người mua hiểu sai trạng thái | System/acceptance | — | Cần kiểm tra nội dung và nhiệm vụ người dùng |

### 8.2. Không bắt buộc mọi requirement phải có test ở mọi cấp

Một yêu cầu thuần hiển thị thông báo có thể chỉ cần system/UI test và acceptance test nếu rủi ro phù hợp. Một hàm tính thuế có thể cần nhiều unit test và integration test để xác minh dữ liệu thuế được truyền đúng, nhưng không nhất thiết cần một E2E test cho mọi giá trị.

Hãy chọn cấp độ dựa trên:

- Mức độ nghiêm trọng và khả năng xảy ra của lỗi.
- Độ phức tạp và số ranh giới liên quan.
- Khả năng tái hiện và quan sát lỗi ở cấp thấp.
- Chi phí tạo dữ liệu, môi trường và bảo trì.
- Mức tin cậy cần thiết trước khi phát hành.

Không dùng quy tắc “mỗi requirement phải có đúng năm test” hoặc “mỗi test phải xuất hiện ở tất cả các cấp”. Số lượng không phải mục tiêu độc lập.

## 9. Ma trận truy vết và tổng hợp bằng chứng

Một ma trận hữu ích nối được:

**Requirement → Claim → Risk → Test level → Test case → Test run → Evidence → Defect/decision.**

Ví dụ:

| Requirement | Claim / risk | Test | Level | Run/evidence | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| REQ-STOCK-01 | C-02: không giữ vượt tồn | UT-STOCK-02 | Unit | Run U-104, kết quả tham số | Pass |
| REQ-STOCK-01 | C-02: dữ liệu kho nhất quán | IT-STOCK-02 | Component integration | Run I-031, bản ghi trước/sau | Pass |
| REQ-STOCK-01 | C-03: không race condition | IT-STOCK-03 | Component integration | Run I-032, hai request đồng thời | Fail |
| REQ-STOCK-01 | C-04: đơn không xác nhận khi giữ thất bại | SYS-ORDER-04 | System | Chưa chạy vì defect chặn luồng | Blocked |
| REQ-STOCK-01 | C-06: thông báo dễ hiểu | AT-ORDER-06 | Acceptance | Pilot chưa được lên lịch | Not run |

Các trạng thái trong bảng là ví dụ minh họa, không phải kết quả test thật. Chúng cho thấy không nên gộp mọi thông tin thành một nhãn “requirement pass”. Dù unit test pass, một integration test fail ở rủi ro đồng thời vẫn khiến yêu cầu chưa có đủ bằng chứng.

### 9.1. Đọc ma trận để quyết định bước tiếp theo

- **Unit pass, integration fail:** logic cô lập có thể đúng nhưng contract, transaction hoặc persistence có vấn đề. Điều tra ranh giới component trước.
- **Integration pass, system fail:** các component riêng lẻ phối hợp được trong test nhưng luồng toàn hệ thống có thể sai do cấu hình, thứ tự, UI, dữ liệu hoặc state transition.
- **System pass, acceptance fail:** sản phẩm có thể đáp ứng đặc tả kỹ thuật nhưng chưa phù hợp cách người dùng thực hiện công việc; cần xem lại quy trình, thông báo hoặc yêu cầu.
- **Acceptance pass, security test fail:** người dùng hoàn thành nhiệm vụ không bù được vi phạm bảo mật; cần xử lý theo cổng chuyên môn.
- **Test blocked:** chưa có bằng chứng để kết luận; phải nêu nguyên nhân, người phụ trách và ảnh hưởng.

### 9.2. Tránh báo cáo coverage gây hiểu nhầm

Không nên nói “REQ-STOCK-01 đã test 100%” nếu:

- Chỉ có unit tests cho hàm kiểm tra số lượng.
- Chưa thử transaction hoặc request đồng thời.
- Chưa kiểm tra luồng Order–Inventory.
- Chưa xác minh đơn và thanh toán khi giữ hàng thất bại.
- Chưa có bằng chứng acceptance nếu mục tiêu sử dụng nằm trong phạm vi.

Thay vào đó, báo cáo theo claim và loại bằng chứng: “Logic số lượng có unit tests cho các biên; persistence đã được kiểm tra trong component integration; concurrency test đang fail; system và acceptance chưa hoàn tất.” Cách diễn đạt này giúp người ra quyết định hiểu phần nào đã được chứng minh.

## 10. Phối hợp dữ liệu, môi trường và quan sát giữa các cấp

Một bộ test xuyên cấp cần dữ liệu nhất quán nhưng không nhất thiết dùng cùng một fixture ở mọi cấp:

| Cấp độ | Dữ liệu/môi trường thường dùng | Điều cần kiểm soát |
| --- | --- | --- |
| Unit | Giá trị trực tiếp, object giả lập, clock giả lập | Dữ liệu nhỏ, xác định, độc lập |
| Component integration | DB/container/service thật hoặc môi trường test cô lập | Seed/reset, transaction, schema và quyền |
| System integration | Sandbox hoặc endpoint test của dịch vụ ngoài | Credential, contract, rate limit, callback và dữ liệu đối tác |
| System | Môi trường tích hợp có cấu hình gần thực tế | Build, feature flag, data flow, log và trạng thái cuối |
| Acceptance | Môi trường và dữ liệu đại diện cho nhiệm vụ người dùng | Quyền, tính dễ hiểu, dữ liệu an toàn và người tham gia |

### 10.1. Dùng cùng dữ liệu logic, nhưng chuẩn bị phù hợp từng cấp

Ví dụ “tồn ban đầu là 5, hai request cùng đặt 4” có thể được thể hiện khác nhau:

- Unit: truyền `available=5`, `requested=4` vào hàm.
- Component integration: seed sản phẩm P-100 với tồn 5 trong DB test.
- System integration: thiết lập tồn 5 ở hệ thống kho sandbox và gửi request qua contract.
- System: chuẩn bị hai tài khoản và hai phiên mua hàng cùng đặt 4.
- Acceptance: người dùng thực hiện nhiệm vụ mua hàng trong kịch bản có cạnh tranh tồn.

Không nên chia sẻ một DB test duy nhất giữa các suite song song nếu việc reset dữ liệu có thể làm hỏng test khác. Có thể dùng namespace, fixture riêng, transaction rollback hoặc dữ liệu được tạo theo test run.

### 10.2. Quan sát được hậu điều kiện

Để chứng minh không vượt tồn, chỉ nhìn thông báo “hết hàng” là chưa đủ. Cần xác định điểm quan sát đáng tin cậy:

- Bản ghi reservation.
- Số lượng available/committed theo quy tắc tồn kho.
- Trạng thái đơn.
- Trạng thái giao dịch thanh toán.
- Event hoặc callback được phát.
- Thông tin hiển thị cho người mua.

Log và trace cần có correlation ID hoặc định danh tương đương để nối các request qua dịch vụ. Không ghi bí mật hoặc dữ liệu nhạy cảm không cần thiết vào bằng chứng.

## 11. Regression: chọn lại các cấp độ sau khi thay đổi

Khi sửa một defect ở Inventory Service, không phải lúc nào cũng cần chạy lại toàn bộ test của sản phẩm. Nhưng chỉ chạy unit test mới cũng có thể chưa đủ.

Quy trình đánh giá ảnh hưởng:

1. Xác định component, API, schema, state và requirement bị thay đổi.
2. Tìm test đã phát hiện defect và các test cùng bảo vệ claim liên quan.
3. Chạy test ở cấp thấp để xác minh logic sửa.
4. Chạy integration tests cho các ranh giới bị ảnh hưởng.
5. Chạy system/acceptance tests cho luồng quan trọng nếu thay đổi ảnh hưởng kết quả người dùng.
6. Bổ sung test cho nguyên nhân gốc để lỗi không tái diễn.
7. Ghi rõ các cấp chưa chạy và rủi ro còn lại.

Ví dụ, sửa transaction để chống giữ hàng trùng:

- Unit: kiểm tra logic phân loại kết quả giữ hàng.
- Component integration: chạy hai request đồng thời trên DB test.
- System: xác nhận đơn không vượt tồn và trạng thái UI/API nhất quán.
- Acceptance: xác nhận người mua nhận hướng xử lý phù hợp khi hết hàng.

Regression scope phụ thuộc mức ảnh hưởng. Không cần lặp lại mọi test không liên quan, nhưng cũng không được bỏ qua một cấp có thể phát hiện hậu quả mới.

## 12. Tổ chức thực thi theo pipeline

Một pipeline có thể chia các nhóm test theo tốc độ và phụ thuộc:

```mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Static checks + Unit tests"]
    B --> C{"Đạt?"}
    C -->|"Không"| X["Phản hồi nhanh cho developer"]
    C -->|"Có"| D["Component / API integration"]
    D --> E{"Đạt?"}
    E -->|"Không"| Y["Điều tra contract, dữ liệu, transaction"]
    E -->|"Có"| F["System / System integration"]
    F --> G{"Đạt?"}
    G -->|"Không"| Z["Điều tra luồng xuyên hệ thống"]
    G -->|"Có"| H["Acceptance / UAT / Operational checks"]
    H --> I["Tổng hợp bằng chứng và rủi ro"]
    I --> J["Quyết định bàn giao theo thẩm quyền"]
```

Đây là một ví dụ tổ chức, không bắt buộc mọi test phải chờ nhau theo thứ tự. Một số integration tests có thể chạy song song với unit tests; acceptance tests có thể được chuẩn bị trong lúc phát triển; operational checks có thể chạy ở pipeline riêng. Cần cân bằng thời gian phản hồi với mức rủi ro và độ ổn định của môi trường.

### 12.1. Smoke test và regression test ở đâu?

**Smoke testing** là kiểm tra nhanh những chức năng/đường đi cốt lõi để biết build hoặc môi trường có đủ điều kiện cho kiểm thử sâu hơn. Nó có thể chạy ở system hoặc integration level tùy nội dung.

**Regression testing** là kiểm thử lại để phát hiện tác động không mong muốn do thay đổi. Đây không phải một test level riêng; regression tests có thể tồn tại ở unit, integration, system và acceptance.

Ví dụ:

- Unit regression: giữ lại test cho lỗi sai ngưỡng tồn kho.
- Integration regression: giữ test cho lỗi rollback khi ghi reservation thất bại.
- System regression: giữ test cho luồng đặt hàng sau callback trễ.
- Acceptance regression: xác nhận nhiệm vụ mua hàng quan trọng vẫn hoàn thành sau thay đổi.

### 12.2. Entry/exit criteria và trạng thái blocked

Trước khi chạy một cấp độ, cần xác định:

**Entry criteria**

- Build, component và dependency đúng phiên bản.
- Môi trường, dữ liệu và quyền đã sẵn sàng.
- Test basis và oracle được thống nhất.
- Các lỗi chặn ở cấp trước đã xử lý hoặc có quyết định rõ.

**Exit criteria**

- Test trong phạm vi đã được chạy hoặc có lý do chưa chạy.
- Kết quả, defect, log và evidence được ghi.
- Rủi ro còn lại được mô tả theo claim.
- Người có thẩm quyền quyết định bước tiếp theo.

Nếu system test bị chặn vì Inventory Service sandbox không sẵn sàng, không nên ghi pass. Có thể ghi **blocked** và tiếp tục những test độc lập khác nếu chúng vẫn có oracle hợp lệ.

## 13. Những sai lầm thường gặp khi kết hợp cấp độ

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ có unit test cho yêu cầu xuyên nhiều dịch vụ | Không kiểm tra contract, transaction và luồng tổng thể | Bổ sung integration/system tests theo rủi ro |
| Lặp cùng assertion ở mọi cấp | Suite lớn nhưng không tăng bằng chứng | Ghi câu hỏi và oracle riêng cho từng cấp |
| Mọi lỗi đều đẩy lên E2E | Khó chẩn đoán, chậm và phụ thuộc môi trường | Phát hiện logic ở unit/component, tích hợp ở ranh giới |
| Dùng mock ở test rồi báo đã xác minh hệ thống ngoài | Bằng chứng bị diễn giải quá mức | Nêu rõ dependency giả lập và bổ sung system integration khi cần |
| Một test pass được gắn vào toàn bộ requirement | Coverage bị thổi phồng | Liên kết test với claim/assertion cụ thể |
| Không có hậu điều kiện dữ liệu | API trả thành công nhưng dữ liệu sai vẫn lọt | Kiểm tra trạng thái và tác động phụ cần thiết |
| Không kiểm thử tương tranh cho tài nguyên dùng chung | Lỗi race condition có thể lọt | Thiết kế concurrency test ở cấp có transaction thật |
| Acceptance chỉ là demo do developer điều khiển | Không có bằng chứng người dùng tự hoàn thành nhiệm vụ | Giao nhiệm vụ cho người dùng đại diện và quan sát |
| Không cập nhật ma trận sau thay đổi | Test cũ không còn chứng minh yêu cầu hiện hành | Truy vết phiên bản và đánh giá regression |
| Báo “100% test pass” mà không nói scope | Người ra quyết định hiểu nhầm độ tin cậy | Báo level, claim, scope, build, giới hạn và rủi ro |

## 14. Bài tập vận dụng và đáp án tham khảo

### Bài tập 1 — Phân rã yêu cầu

Yêu cầu: “Khi người dùng thanh toán thành công, đơn phải được cập nhật và thông báo được gửi.”

**Câu hỏi:** Nêu ít nhất bốn claim có thể kiểm chứng và cấp độ phù hợp.

**Đáp án gợi ý:**

- Mapping mã giao dịch và đơn đúng: unit/component integration.
- Callback hợp lệ được xác thực: system integration/security.
- Trạng thái đơn chỉ chuyển sau kết quả thanh toán theo chính sách: component integration/system.
- Callback lặp không tạo giao dịch logic trùng: unit + system integration.
- Người mua nhận thông báo đúng trạng thái: system/acceptance.

### Bài tập 2 — Phát hiện bằng chứng chưa đủ

Một nhóm báo “REQ-STOCK-01 pass” vì unit test cho hàm `can_reserve` đều đạt.

**Câu hỏi:** Những điều gì chưa được chứng minh?

**Đáp án gợi ý:** Chưa chứng minh transaction và dữ liệu kho, cạnh tranh đồng thời, contract giữa Order và Inventory, trạng thái đơn khi giữ hàng thất bại, retry/idempotency và trải nghiệm người mua. Cần phân rã claim và chọn cấp độ bổ sung.

### Bài tập 3 — Phân biệt test lặp và test bổ sung

Ba test ở unit, integration và system đều chỉ assert “response code bằng 409” khi hết hàng.

**Câu hỏi:** Làm thế nào để mỗi test bổ sung bằng chứng?

**Đáp án gợi ý:** Unit kiểm tra logic từ available/requested; integration kiểm tra transaction và dữ liệu kho không đổi sai; system kiểm tra đơn không CONFIRMED, không có thanh toán trái chính sách và UI hiển thị hướng xử lý. Mã 409 chỉ là một phần assertion, không đủ cho mọi hậu điều kiện.

### Bài tập 4 — Chọn cấp độ cho race condition

Hai request cùng giữ 4 sản phẩm khi tồn là 5. Unit test đều pass nhưng cả hai request thực tế đều thành công.

**Câu hỏi:** Cấp độ nào cần ưu tiên để tái hiện? Cần kiểm tra gì?

**Đáp án gợi ý:** Component integration test với transaction/DB thật trong môi trường test, có thể bổ sung system test xuyên Order–Inventory. Kiểm tra tổng reservation không vượt 5, tối đa một request thành công trong kịch bản cụ thể, không có đơn hoặc thanh toán sai và trạng thái cuối nhất quán.

### Bài tập 5 — Xác định phạm vi

Một đợt test chỉ dùng sandbox thanh toán, không kết nối ngân hàng thật.

**Câu hỏi:** Có thể báo đã kiểm thử system integration với cổng thanh toán thật không?

**Đáp án gợi ý:** Không. Có thể báo đã kiểm thử contract/luồng tích hợp với sandbox, ghi rõ môi trường và cấu hình. Việc chưa kết nối cổng thật là giới hạn/rủi ro cần nêu; không được diễn giải quá mức bằng chứng.

### Bài tập 6 — Tổng hợp trạng thái

Một yêu cầu có bốn claim:

- C-01 unit pass.
- C-02 integration pass.
- C-03 concurrency fail.
- C-04 acceptance chưa chạy.

**Câu hỏi:** Có thể báo requirement pass không? Cần báo cáo thế nào?

**Đáp án gợi ý:** Không thể báo toàn bộ requirement pass. Cần nêu rõ từng claim, cấp độ và trạng thái; C-03 là failure cần điều tra, C-04 chưa có bằng chứng. Quyết định bàn giao phụ thuộc tác động của lỗi và quyền chấp nhận rủi ro.

### Bài tập 7 — Regression theo ảnh hưởng

Developer sửa Order Service để không xác nhận đơn khi giữ hàng thất bại.

**Câu hỏi:** Nên chạy lại những test nào?

**Đáp án gợi ý:** Unit tests của logic chuyển trạng thái; integration tests Order–Inventory và rollback; system tests cho luồng thành công/thất bại, retry và trạng thái thanh toán; acceptance test liên quan nếu thông báo hoặc quy trình người mua thay đổi. Cần chọn theo phân tích ảnh hưởng, không chạy tùy tiện hoặc chỉ chạy một unit test.

## 15. Checklist kết hợp bằng chứng giữa các cấp

- [ ] Yêu cầu đã được phân rã thành claim hoặc hành vi có thể kiểm chứng.
- [ ] Mỗi claim quan trọng có rủi ro và hậu quả được xác định.
- [ ] Cấp độ được chọn theo vị trí lỗi có thể phát sinh và bằng chứng cần thu thập.
- [ ] Test ở mỗi cấp có câu hỏi, oracle và assertion riêng; không lặp chỉ để tăng số lượng.
- [ ] Đã xem xét logic, contract, transaction, tích hợp ngoài, luồng hệ thống và nhiệm vụ người dùng khi liên quan.
- [ ] Test double/mock/sandbox được ghi rõ; không diễn giải quá phạm vi.
- [ ] Dữ liệu, build, môi trường, vai trò và dependency có thể tái tạo.
- [ ] Hậu điều kiện được kiểm tra ở nơi có thẩm quyền quan sát phù hợp.
- [ ] Ma trận truy vết nối requirement, claim, risk, test, run và evidence.
- [ ] Kết quả pass/fail/blocked được báo theo từng claim và cấp độ.
- [ ] Regression được chọn theo tác động của thay đổi.
- [ ] Rủi ro chưa có bằng chứng được nêu rõ trước khi bàn giao.

---

## Ghi nhớ

Một yêu cầu thường chứa nhiều khía cạnh cần chứng minh. **Unit/component testing** kiểm tra logic nhỏ; **integration testing** kiểm tra tương tác và dữ liệu qua ranh giới; **system testing** kiểm tra hành vi xuyên hệ thống; **acceptance testing** xác nhận giải pháp phục vụ nhu cầu và tiêu chí chấp nhận. Hãy phân rã yêu cầu thành claim, nối mỗi claim với rủi ro và chọn cấp độ có thể cung cấp bằng chứng trực tiếp nhất. Các cấp độ cần **bổ sung** cho nhau bằng oracle và hậu điều kiện riêng, không chỉ lặp cùng một assertion. Ma trận truy vết giúp nhìn rõ phần đã chứng minh, phần còn fail hoặc blocked và giới hạn của môi trường. Chỉ khi tổng hợp những bằng chứng đó theo rủi ro, nhóm mới có cơ sở đáng tin cậy để đánh giá yêu cầu và quyết định bàn giao.
