# Độ bao phủ và lý do số phần trăm không chứng minh chất lượng

## 1. Vấn đề: kiểm thử đã đi qua bao nhiêu mã, và đã kiểm tra đúng điều gì?

Trong kiểm thử phần mềm, **độ bao phủ** (*coverage*) là một nhóm thước đo cho biết các phép kiểm thử đã thực thi hoặc kiểm tra được bao nhiêu phần của một đối tượng cần kiểm tra. Đối tượng đó có thể là câu lệnh, nhánh điều khiển, điều kiện logic, yêu cầu nghiệp vụ hay một tập tình huống đã xác định.

Ví dụ, báo cáo *90% line coverage* thường có nghĩa là trong phạm vi mã được công cụ đo, 90% dòng mã có thể thực thi đã được chạy ít nhất một lần khi chạy bộ kiểm thử. Con số này hữu ích: nó giúp tìm phần mã **chưa được thử chạy**. Tuy nhiên, nó không trả lời liệu các phép kiểm thử có phát hiện được kết quả sai, có kiểm tra ranh giới dữ liệu, hay có bảo vệ các yêu cầu quan trọng hay không.

Phân biệt ba câu hỏi:

1. **Đã chạy đến mã đó chưa?** Độ bao phủ thực thi giúp trả lời.
2. **Đã quan sát và xác nhận hành vi đúng chưa?** Cần phép kiểm tra kết quả (*assertion*), đặc tả và dữ liệu thử có ý nghĩa.
3. **Nếu mã có lỗi, kiểm thử có khả năng phát hiện không?** Cần đánh giá sức mạnh phát hiện lỗi qua tình huống biên, trường hợp sai, kiểm thử đột biến và các kỹ thuật khác.

Một bài kiểm thử có thể chạy qua hàm mà không có phép xác nhận nào. Khi ấy, độ bao phủ vẫn tăng dù hàm trả về kết quả sai. Vì vậy:

> **Coverage đo việc mã được thực thi trong phạm vi quan sát; coverage không tự chứng minh tính đúng đắn của chương trình hay chất lượng bộ kiểm thử.**

Trong nền tảng khoa học máy tính, đây cũng là cách nối **luồng điều khiển** của thuật toán với **bằng chứng về hành vi**: việc đi qua một đường đi trong đồ thị điều khiển không đồng nghĩa đã chứng minh mọi đầu vào trên đường đi ấy đều đúng.

## 2. Những loại độ bao phủ thường gặp

### 2.1. Bao phủ câu lệnh và dòng mã

- **Statement coverage:** tỷ lệ câu lệnh có thể thực thi đã được chạy ít nhất một lần.
- **Line coverage:** tỷ lệ dòng mã có thể thực thi đã được chạy ít nhất một lần, theo cách công cụ xác định và ánh xạ dòng mã.

Công thức khái quát:

```text
Coverage (%) = (Số đơn vị đã bao phủ / Số đơn vị có thể bao phủ) × 100
```

Ở đây, “đơn vị” có thể là dòng, câu lệnh, nhánh hoặc yêu cầu tùy loại phép đo. Mẫu số cũng phụ thuộc phạm vi được cấu hình: mã nguồn của dự án, các tệp bị loại trừ, mã được sinh tự động và cách công cụ xử lý dòng không thể thực thi.

Hai phép đo dòng và câu lệnh gần nhau nhưng **không phải lúc nào trùng nhau**: một dòng có thể chứa nhiều câu lệnh, trong khi một câu lệnh có thể trải trên nhiều dòng.

### 2.2. Bao phủ nhánh

**Branch coverage** đo xem mỗi kết quả rẽ nhánh trong luồng điều khiển đã được thực thi hay chưa, chẳng hạn đường đi đúng và sai của `if`. Nó phát hiện những lỗ hổng mà chỉ nhìn dòng mã khó thấy.

```python
def category(score):
    if score >= 50:
        return "pass"
    return "fail"
```

Chỉ thử `category(80)` sẽ chạy đường đi `True`, nhưng chưa thử đường đi `False`. Thử cả `80` và `30` bao phủ hai nhánh của điều kiện này. Tuy nhiên, việc chạy cả hai nhánh vẫn không cho biết xử lý tại ranh giới `49`/`50` đã được kiểm tra hay chưa.

### 2.3. Bao phủ điều kiện

Một quyết định có thể có nhiều điều kiện con:

```python
if account_active and (email_verified or is_admin):
    allow_login()
```

**Condition coverage** quan sát xem từng điều kiện con có nhận cả giá trị đúng và sai trong quá trình thử hay không. Do toán tử `and` và `or` có cơ chế *short-circuit* (dừng đánh giá khi đã biết kết quả), không phải điều kiện nào cũng được tính toán ở mỗi lần chạy. Các công cụ có thể có định nghĩa và mức hỗ trợ khác nhau.

**MC/DC** (*Modified Condition/Decision Coverage*) đi xa hơn: mỗi điều kiện con cần được chứng minh là có thể **ảnh hưởng độc lập** đến kết quả quyết định trong các cặp trường hợp thích hợp. Kỹ thuật này thường quan trọng trong những lĩnh vực có yêu cầu bảo đảm cao, nhưng cần hiểu định nghĩa chính xác và công cụ áp dụng trước khi diễn giải số liệu.

### 2.4. Bao phủ đường đi

**Path coverage** xét các đường đi có thể xảy ra trong đồ thị luồng điều khiển. Với nhiều nhánh, vòng lặp và lời gọi hàm, số đường đi có thể tăng rất nhanh; vòng lặp còn có thể sinh vô hạn số lần lặp về mặt lý thuyết. Vì vậy, “100% mọi đường đi” thường không phải mục tiêu khả thi trong chương trình thực tế.

| Loại độ bao phủ | Câu hỏi được trả lời | Điều chưa được bảo đảm |
| --- | --- | --- |
| Dòng/câu lệnh | Mã nào đã được thực thi? | Có kiểm tra đúng kết quả hay không |
| Nhánh | Các lối rẽ điều khiển đã được đi qua chưa? | Mọi tổ hợp đầu vào và giá trị biên |
| Điều kiện | Từng biểu thức logic con đã có đúng/sai chưa? | Các điều kiện có tác động độc lập hoặc nghiệp vụ đúng |
| MC/DC | Mỗi điều kiện con đã cho thấy ảnh hưởng độc lập lên quyết định chưa? | Chất lượng đặc tả, kiểm thử tích hợp hay hệ thống |
| Đường đi | Những chuỗi quyết định nào đã được thử? | Tính khả thi của việc vét cạn và mọi lỗi theo dữ liệu |
| Yêu cầu/tình huống | Những yêu cầu hoặc kịch bản đã được liên kết với kiểm thử nào? | Kiểm thử liên kết thực sự mạnh và yêu cầu đã đầy đủ |

**Lưu ý:** Một báo cáo ghi “100% coverage” mà không nêu rõ loại độ bao phủ, phạm vi mã, cấu hình đo và tập kiểm thử được chạy thì chưa đủ để diễn giải.

## 3. Ví dụ: 100% bao phủ nhánh nhưng vẫn sai quy tắc nghiệp vụ

Giả sử một cửa hàng có quy tắc tính phí giao hàng:

- Khách **không phải thành viên** được miễn phí nếu đơn hàng từ **500.000 đồng**.
- Khách **thành viên** được miễn phí nếu đơn hàng từ **300.000 đồng**.
- Các đơn hàng còn lại chịu phí **30.000 đồng**.
- `total` là giá trị đơn hàng không âm; `member` là giá trị Boolean.

Lập trình viên vô tình viết:

```python
# shipping.py — phiên bản có lỗi
def shipping_fee(total: int, member: bool) -> int:
    if total >= 500_000 or member:
        return 0
    return 30_000
```

Với điều kiện `or member`, **mọi thành viên đều được miễn phí**, kể cả khi chỉ mua hàng 100.000 đồng. Đây là lỗi làm sai quy tắc ngưỡng 300.000 đồng.

Một bộ kiểm thử ban đầu:

```python
from shipping import shipping_fee

def test_free_shipping_for_large_order():
    assert shipping_fee(600_000, False) == 0

def test_shipping_for_small_nonmember_order():
    assert shipping_fee(200_000, False) == 30_000
```

Với phạm vi đo chỉ gồm hàm `shipping_fee` ở phiên bản trên, hai bài kiểm thử đi qua **toàn bộ câu lệnh có thể thực thi** và **cả hai kết quả của nhánh `if`**. Bởi vậy, một phép đo line/statement/branch phù hợp có thể báo **100%** cho hàm này. Cả hai phép `assert` đều đúng.

Nhưng trường hợp quan trọng lại chưa xuất hiện:

```python
def test_small_member_still_pays_shipping():
    assert shipping_fee(100_000, True) == 30_000
```

Phép kiểm thử thứ ba **thất bại** với mã có lỗi vì hàm trả về `0`. Điều đáng chú ý: thêm bài kiểm thử này có thể **không làm tăng tỷ lệ bao phủ dòng hoặc nhánh**, vì tất cả các dòng và nhánh tương ứng đã được đi qua từ trước. Nó vẫn làm bộ kiểm thử **tốt hơn rõ rệt** do phát hiện một lỗi nghiệp vụ thực sự.

Phiên bản đã sửa:

```python
# shipping.py — phiên bản đúng quy tắc và kiểm tra đầu vào
def shipping_fee(total: int, member: bool) -> int:
    if total < 0:
        raise ValueError("total must be non-negative")

    if total >= 500_000 or (member and total >= 300_000):
        return 0
    return 30_000
```

Điều kiện miễn phí giờ thể hiện hai trường hợp độc lập: tổng tiền đạt 500.000 đồng, **hoặc** là thành viên **và** tổng tiền đạt 300.000 đồng. Việc kiểm tra `total < 0` là cách làm rõ tiền điều kiện của hàm: nếu hệ thống đầu vào cho phép số âm, có thể chọn chính sách xử lý khác nhưng phải đặc tả và kiểm thử nhất quán.

### 3.1. Thiết kế kiểm thử từ quy tắc và ranh giới

| Đầu vào: tổng tiền | Thành viên? | Phí kỳ vọng | Điều cần kiểm tra |
| ---: | :---: | ---: | --- |
| 0 | Không | 30.000 | Giá trị thấp nhất hợp lệ |
| 299.999 | Có | 30.000 | Ngay dưới ngưỡng thành viên |
| 300.000 | Có | 0 | Đúng ngưỡng thành viên |
| 300.001 | Có | 0 | Ngay trên ngưỡng thành viên |
| 499.999 | Không | 30.000 | Ngay dưới ngưỡng thường |
| 500.000 | Không | 0 | Đúng ngưỡng thường |
| 500.001 | Không | 0 | Ngay trên ngưỡng thường |
| 100.000 | Có | 30.000 | Phát hiện lỗi `or member` |
| -1 | Bất kỳ | Ném `ValueError` | Dữ liệu không hợp lệ |

Có thể triển khai các trường hợp này bằng một bảng tham số:

```python
import pytest
from shipping import shipping_fee

@pytest.mark.parametrize(
    "total,member,expected",
    [
        (0, False, 30_000),
        (299_999, True, 30_000),
        (300_000, True, 0),
        (300_001, True, 0),
        (499_999, False, 30_000),
        (500_000, False, 0),
        (500_001, False, 0),
        (100_000, True, 30_000),
    ],
)
def test_shipping_fee_rules(total, member, expected):
    assert shipping_fee(total, member) == expected

def test_shipping_fee_rejects_negative_total():
    with pytest.raises(ValueError):
        shipping_fee(-1, False)
```

Ví dụ minh họa ba kỹ thuật bổ sung cho coverage:

1. **Phân hoạch tương đương:** chọn trường hợp đại diện của các nhóm đầu vào có cùng cách xử lý (thành viên/không, dưới/đạt ngưỡng).
2. **Phân tích giá trị biên:** kiểm tra ngay dưới, tại và trên mỗi ngưỡng.
3. **Kiểm thử âm tính:** xác minh hành vi đối với đầu vào không hợp lệ hoặc trạng thái bất thường.

Số ca kiểm thử nhiều hơn không tự động tốt hơn. Chất lượng đến từ việc chọn ca có khả năng phân biệt một cài đặt đúng với các cài đặt sai hợp lý.

## 4. Vì sao một tỷ lệ phần trăm cao vẫn không chứng minh chất lượng?

### 4.1. Thực thi khác với xác nhận kết quả

```python
def test_user_creation():
    create_user("mai@example.com")  # Chỉ gọi hàm, chưa xác nhận kết quả
```

Nếu lệnh không ném lỗi, bài kiểm thử có thể được ghi nhận là qua. Nó chưa chứng minh rằng người dùng đã được lưu, email được chuẩn hóa, mật khẩu được bảo vệ, giao dịch được hoàn tất hay thông báo được gửi đúng một lần.

Một bài kiểm thử có **oracle** là tiêu chuẩn để xác định kết quả đúng: giá trị kỳ vọng, trạng thái hệ thống, bất biến, hợp đồng API hoặc sự kiện quan sát được. Không có oracle đáng tin cậy, nhiều lệnh được chạy qua vẫn chưa tạo bằng chứng đủ mạnh.

### 4.2. Một nhánh có thể chứa vô số trường hợp dữ liệu

Điều kiện `age >= 18` có hai nhánh, nhưng mỗi nhánh chứa nhiều giá trị đầu vào. Bao phủ hai nhánh bằng `age=20` và `age=15` chưa kiểm tra sát ranh giới `17` và `18`, dữ liệu thiếu, kiểu sai, số âm hay giá trị cực lớn. Một bài kiểm thử dùng đúng **nhóm tương đương** và **ranh giới** có thể phát hiện lỗi mà hàng chục bài thử thông thường bỏ qua.

### 4.3. Dữ liệu trạng thái và tương tác không nằm trọn trong từng dòng mã

Lỗi có thể chỉ xảy ra khi có điều kiện kết hợp: người dùng thiếu quyền, phiên đăng nhập hết hạn, cấu hình múi giờ khác, dữ liệu Unicode, cơ sở dữ liệu trễ, tác vụ chạy lại, cache cũ hoặc hai yêu cầu đến cùng lúc. Bao phủ đơn vị chức năng riêng lẻ không tự xác nhận cách các thành phần tương tác.

Ví dụ, một hàm trừ số dư có thể đúng trong mỗi lần gọi riêng, nhưng khi hai yêu cầu đồng thời đọc cùng số dư ban đầu, việc cập nhật không đồng bộ có thể tạo **lost update**. Cả hai lần thực thi đều đi qua những dòng mã tương tự nhau; coverage không chứng minh tính nguyên tử hay tính nhất quán.

### 4.4. Chưa chạm vào mã chưa chắc là ưu tiên cao, và đã chạm cũng chưa chắc an toàn

Một nhánh ghi log lỗi hiếm gặp có thể tạm thời chưa được bao phủ, trong khi một chức năng thanh toán đã được chạy qua nhưng thiếu kiểm tra tiền tệ, làm tròn và xử lý giao dịch lặp. Đánh giá rủi ro cần xem **hậu quả khi sai**, **khả năng xảy ra**, và **mức độ phát hiện lỗi**, chứ không chỉ xem tỷ lệ chung.

### 4.5. Mẫu số có thể khác nhau

Hai nhóm cùng báo `85%` có thể đo trên phạm vi hoàn toàn khác nhau:

- Nhóm A chỉ đo mã nghiệp vụ mới; nhóm B đo cả mã tích hợp và mã cũ.
- Nhóm A loại trừ nhiều tệp hoặc nhánh; nhóm B giữ lại.
- Nhóm A đo dòng; nhóm B đo nhánh.
- Nhóm A chạy unit tests; nhóm B kết hợp unit và integration tests nhưng có phần mã không được instrument.

Vì vậy, phải đọc **cấu hình đo và phần bị loại trừ** trước khi so sánh. Không nên coi phần trăm giữa hai dự án hoặc hai phiên bản công cụ là hoàn toàn tương đương.

### 4.6. Kiểm thử và báo cáo có thể sai

Các khả năng bao gồm: mock mô phỏng sai hệ thống thật, test chỉ khẳng định đúng giá trị đang do chính mã được kiểm tra tạo ra, thiết lập môi trường khác sản xuất, test chạy không ổn định (*flaky*), report cũ, hoặc trình đo không quan sát được các tiến trình con. Phải phân biệt chất lượng **dữ liệu đo** với chất lượng **bài kiểm thử**.

## 5. Các hình thức kiểm thử bổ sung cho độ bao phủ

Coverage nên được dùng như một bản đồ chỉ phần chưa có bằng chứng thực thi; các kỹ thuật sau tạo thêm bằng chứng về tính đúng đắn và khả năng chịu lỗi.

| Kỹ thuật | Cách dùng | Loại lỗ hổng giúp phát hiện |
| --- | --- | --- |
| Kiểm thử dựa trên yêu cầu | Biến quy tắc thành ví dụ đầu vào/đầu ra và tiêu chí chấp nhận | Bỏ sót hoặc hiểu sai nghiệp vụ |
| Phân hoạch tương đương và giá trị biên | Chọn nhóm dữ liệu, điểm cận dưới/cận trên | Sai điều kiện so sánh, sai ngưỡng |
| Kiểm thử thuộc tính (*property-based testing*) | Kiểm tra bất biến trên nhiều dữ liệu sinh được | Quan hệ sai giữa các đầu vào, trường hợp ít được nghĩ đến |
| Kiểm thử đột biến (*mutation testing*) | Cố tình thay đổi mã rồi xem test có báo lỗi không | Bộ kiểm thử quá yếu dù coverage cao |
| Tích hợp và hợp đồng | Kiểm tra giao tiếp giữa dịch vụ, cơ sở dữ liệu, hàng đợi, API | Sai hợp đồng, cấu hình, giao dịch, tuần tự sự kiện |
| Kiểm thử lỗi và phục hồi | Giả lập timeout, mất kết nối, retry, crash | Thiếu xử lý lỗi và phục hồi |
| Hiệu năng, tải và an toàn bảo mật | Đo dưới tải; thử quyền truy cập, dữ liệu độc hại | Chậm, nghẽn, rò dữ liệu, vi phạm phân quyền |
| Khám phá thủ công có mục tiêu | Khai thác hành vi bất ngờ và góc nhìn người dùng | Các giả định sai chưa được mã hóa thành test |

### 5.1. Kiểm thử thuộc tính

Không nhất thiết phải liệt kê mọi tổng tiền mới kiểm tra được tính nhất quán của `shipping_fee`. Từ quy tắc nghiệp vụ, có thể suy ra các **bất biến**:

- Phí giao hàng luôn thuộc tập `{0, 30_000}` với đầu vào hợp lệ.
- Với cùng một đơn hàng, chuyển từ không thành viên sang thành viên **không được làm phí tăng**.
- Với một trạng thái thành viên cố định, tăng tổng tiền **không được làm phí tăng**.
- Đơn hàng đạt từ 500.000 đồng luôn miễn phí cho cả hai loại khách.

Các bất biến tạo thêm cách kiểm thử khi tập đầu vào lớn. Tuy vậy, chúng vẫn phải dựa trên đặc tả thật: một bất biến đặt sai có thể khiến bài kiểm thử khẳng định sai rất đều đặn.

### 5.2. Kiểm thử đột biến: đo sức mạnh phát hiện lỗi

Trong *mutation testing*, công cụ tạo các phiên bản mã bị thay đổi nhỏ có chủ ý, gọi là **mutant**: đổi `>=` thành `>`, đổi `and` thành `or`, thay số ngưỡng hoặc đổi kết quả trả về. Chạy bộ kiểm thử lên các phiên bản này:

- Mutant **bị diệt** (*killed*) khi ít nhất một bài kiểm thử thất bại do thay đổi đó.
- Mutant **sống sót** (*survived*) khi bộ kiểm thử vẫn qua; đây là dấu hiệu cần xem liệu có thiếu tình huống hoặc assertion hay không.
- Có mutant **tương đương** (*equivalent*): thay đổi cú pháp nhưng giữ nguyên hành vi quan sát được trên miền đầu vào hợp lệ; không thể kỳ vọng test phân biệt nó với chương trình gốc.

Một cách tính thông dụng là:

```text
Mutation score = Số mutant bị diệt
                 / Số mutant hợp lệ, không tương đương × 100%
```

Trong thực tế, công cụ còn có cách xử lý mutant timeout, lỗi biên dịch, không được bao phủ và mutant tương đương khác nhau. Vì vậy phải kiểm tra quy tắc tính của công cụ trước khi so sánh điểm số.

Ở ví dụ phí giao hàng, nếu đổi `total >= 300_000` thành `total > 300_000`, một test tại **đúng 300.000** sẽ diệt được mutant; các test ở 100.000 và 400.000 có thể đều không phân biệt được hai phiên bản. Mutation testing giúp chỉ ra lý do việc chọn **đúng ranh giới** quan trọng hơn việc chỉ đi qua dòng mã.

Mutation score cũng **không phải bằng chứng tuyệt đối** về chất lượng: chất lượng mutant, đặc tả, phạm vi đo và tính thực tế của lỗi đều có giới hạn.

## 6. Dùng công cụ coverage đúng cách

Với Python, có thể dùng `pytest` kết hợp tiện ích `pytest-cov` để đo dòng và nhánh. Ví dụ minh họa cho mô-đun `shipping.py` và bộ test tương ứng:

```bash
python -m pytest --cov=shipping --cov-branch --cov-report=term-missing
```

Lệnh trên yêu cầu môi trường đã cài `pytest` và `pytest-cov`. Công cụ có thể in phần trăm và liệt kê dòng hoặc nhánh chưa được thực thi. Cũng có thể sử dụng `coverage.py` trực tiếp:

```bash
coverage run --branch -m pytest
coverage report -m
```

Đây là **các lệnh hướng dẫn**, không phải kết quả đo thực tế của bài học này. Báo cáo phụ thuộc mã nguồn, bộ test, phiên bản công cụ và cấu hình tại thời điểm chạy.

Đọc báo cáo theo trình tự:

1. **Phạm vi:** Report đo những mô-đun/tệp nào? Có bỏ qua mã quan trọng không?
2. **Đơn vị đo:** Phần trăm này là line, statement hay branch? Có tính các nhánh trong biểu thức phức hợp không?
3. **Vùng chưa phủ:** Các dòng/nhánh còn thiếu có rủi ro gì? Có đường đi không thể đạt, mã chết hoặc đường xử lý lỗi không?
4. **Assertion và tình huống:** Dòng đã chạy qua có được kiểm tra kết quả không? Có kiểm tra điều kiện biên, trạng thái không hợp lệ và hậu quả phụ không?
5. **Tính tin cậy:** Test có độc lập, ổn định, chạy trong môi trường đại diện và thu thập đúng dữ liệu không?

Khi một nhánh chưa được phủ, hãy cân nhắc xem thiếu tình huống cần thử hay đó là nhánh không thể đạt do một bất biến đã được bảo đảm ở tầng trước. Nếu thật sự không thể đạt, nên giải thích hoặc đơn giản hóa thiết kế thay vì tạo test giả chỉ để tăng tỷ lệ.

### 6.1. Đọc hai báo cáo mẫu

Giả sử hai mô-đun có số liệu minh họa sau (không phải số đo thực tế):

| Mô-đun | Line coverage | Branch coverage | Mutation score | Nhận xét cần điều tra |
| --- | ---: | ---: | ---: | --- |
| A | 96% | 65% | 30% | Nhiều nhánh chưa thử; nhiều thay đổi sai không bị test bắt |
| B | 84% | 80% | 76% | Tỷ lệ dòng thấp hơn nhưng cần xem chất lượng test và phần chưa phủ |

Không thể suy ra ngay rằng B “chất lượng hơn” A, bởi độ phức tạp, mức rủi ro, phạm vi đo và mutant có thể khác nhau. Nhưng số liệu này cho thấy **96% dòng** của A không đủ để bỏ qua việc điều tra các nhánh và hiệu lực của phép kiểm thử.

## 7. Xây một chiến lược độ bao phủ có ý nghĩa

Để dùng coverage cho đúng mục đích, hãy tổ chức hoạt động kiểm thử quanh hành vi và rủi ro:

**Bước 1 — Xác định các yêu cầu quan trọng.** Viết rõ quy tắc nghiệp vụ, hợp đồng đầu vào/đầu ra, trường hợp lỗi, điều kiện an toàn dữ liệu và yêu cầu phi chức năng. Ví dụ với phí giao hàng, ranh giới 300.000 và 500.000 là điểm phải thử.

**Bước 2 — Phân tích luồng điều khiển và dữ liệu.** Dùng nhánh, điều kiện, vòng lặp, trạng thái và đầu vào để tìm đường đi dễ bỏ sót. Đối với biểu thức Boolean phức hợp, thử trường hợp có thể phân biệt tác động của mỗi điều kiện.

**Bước 3 — Viết phép xác nhận đủ mạnh.** Kiểm tra giá trị trả về và các tác dụng phụ cần thiết: dữ liệu đã lưu, số lần sự kiện được phát, phản hồi lỗi, quyền truy cập. Tránh chỉ gọi hàm hoặc khẳng định giá trị được sinh từ cùng logic đang kiểm tra.

**Bước 4 — Đo coverage để tìm lỗ hổng.** Xem phần mã mới thay đổi (*diff coverage*) và vùng quan trọng chưa bao phủ. Dùng ngưỡng bao phủ như cảnh báo vệ sinh kỹ thuật nếu có ích, không xem một ngưỡng cố định, chẳng hạn 80% hay 100%, là giấy chứng nhận chất lượng.

**Bước 5 — Tăng sức mạnh phát hiện lỗi.** Bổ sung kiểm thử giá trị biên, thuộc tính, mutation testing, hợp đồng và tích hợp tương ứng với rủi ro. Khi test mới bắt được lỗi nhưng không tăng coverage, đó vẫn là tiến bộ đáng kể.

**Bước 6 — Đánh giá trong vận hành.** Kết hợp kết quả test với lỗi lọt ra sản xuất, quan sát vận hành, tỉ lệ test không ổn định và phân tích nguyên nhân sự cố. Coverage của test tự động không thay thế theo dõi hệ thống thực.

Một số nguyên tắc thực hành:

- **Ưu tiên mã có hậu quả sai lớn:** thanh toán, phân quyền, tính nhất quán dữ liệu, thuật toán quan trọng.
- **Quan sát xu hướng trên cùng phạm vi đo:** nếu coverage giảm sau một thay đổi, đó là tín hiệu cần xem lại test cho phần mã mới.
- **Không “chơi số”:** viết test chỉ để chạy qua dòng, loại trừ tệp tùy tiện hoặc mock hết logic trọng tâm có thể làm báo cáo đẹp nhưng giảm giá trị.
- **Ghi lại ngoại lệ có lý do:** mã không thể đạt hoặc khó instrument cần được giải thích rõ để người đọc hiểu giới hạn của số liệu.
- **Giữ công cụ và môi trường đo nhất quán:** nếu đổi cấu hình, phải ghi nhận để tránh so sánh sai giữa các đợt.

## 8. Góc nhìn khoa học máy tính: luồng điều khiển và giới hạn của quan sát

Một chương trình có thể được biểu diễn bằng **đồ thị luồng điều khiển** (*control-flow graph*, CFG): nút đại diện khối lệnh, cạnh đại diện khả năng chuyển điều khiển giữa các khối. Độ bao phủ nhánh tương ứng với việc đi qua những cạnh quan tâm; độ bao phủ đường đi quan sát các chuỗi cạnh.

Nhưng cùng một đường đi trong CFG có thể được kích hoạt bởi rất nhiều trạng thái dữ liệu khác nhau. Ví dụ, nhánh `total >= 500_000` đều được chọn bởi `500_000` và `10_000_000`, song lỗi tràn số, làm tròn hoặc quy đổi tiền tệ có thể chỉ xảy ra với giá trị cực lớn hoặc kiểu dữ liệu cụ thể. CFG chủ yếu mô tả **cách điều khiển dịch chuyển**, không mô tả hết **ý nghĩa dữ liệu** và **yêu cầu ngoài chương trình**.

Tương tự, kiểm thử là việc lấy mẫu hữu hạn trên không gian các đầu vào, trạng thái và môi trường; tỷ lệ thực thi cao không biến tập mẫu hữu hạn thành một chứng minh hình thức về mọi hành vi. Một số thuộc tính có thể được chứng minh bằng phân tích tĩnh, kiểm chứng mô hình hoặc phương pháp hình thức trong các điều kiện xác định, nhưng những kỹ thuật này cũng có giả định và giới hạn riêng.

Điểm quan trọng khi kết nối khoa học máy tính với kỹ nghệ phần mềm là: **độ bao phủ mô tả phần cấu trúc đã quan sát; đặc tả và phép kiểm tra quyết định việc quan sát đó có ý nghĩa gì.**

## 9. Tự kiểm tra mức hiểu

**Tình huống A.** Một nhóm bổ sung 10 bài kiểm thử, không làm tăng line coverage từ 92%, nhưng phát hiện lỗi tại giá trị biên làm tròn tiền. Công việc đó có giá trị không?

**Trả lời:** Có. Chất lượng kiểm thử tăng vì phát hiện lỗi quan trọng. Dòng mã liên quan đã từng được chạy, nhưng trước đây chưa được kiểm tra với dữ liệu có khả năng bộc lộ sai sót.

**Tình huống B.** Một mô-đun có 100% branch coverage và mọi phép kiểm thử qua. Có thể kết luận mọi đầu vào cho kết quả đúng không?

**Trả lời:** Không. Một nhánh chứa nhiều trường hợp dữ liệu; các phép kiểm thử còn có thể thiếu assertion, sai oracle hoặc không đại diện cho điều kiện vận hành. Cần quay lại quy tắc, ranh giới, bất biến và các rủi ro liên quan.

**Tình huống C.** Một phần mã chưa bao phủ là đường xử lý mất kết nối cơ sở dữ liệu. Nhóm nên làm gì?

**Trả lời:** Đánh giá mức rủi ro, xác định hành vi mong đợi khi kết nối mất, tạo kiểm thử giả lập lỗi/tích hợp nếu khả thi, rồi kiểm tra thông báo lỗi, rollback, retry và khả năng phục hồi. Mục tiêu chính là chứng minh hành vi khi lỗi xảy ra, không chỉ làm dòng báo cáo chuyển sang màu xanh.

**Tình huống D.** Thêm `assert shipping_fee(300_000, True) == 0` vào bài kiểm thử hiện có có thể giúp gì dù branch coverage không đổi?

**Trả lời:** Nó kiểm tra chính xác ranh giới thành viên và có thể bắt lỗi thay điều kiện `>=` thành `>`. Đây là ví dụ về giá trị của kiểm thử dựa trên đặc tả và mutation testing vượt ra ngoài phần trăm bao phủ.

## 10. Ghi nhớ

**Độ bao phủ là công cụ chẩn đoán khoảng trống kiểm thử, không phải chứng chỉ chất lượng.** Cần đọc đúng tên phép đo và phạm vi đo, dùng nó để tìm dòng/nhánh chưa chạy, sau đó kết hợp với yêu cầu, assertion, giá trị biên, kiểm thử đột biến, tích hợp, lỗi vận hành và đánh giá rủi ro. Câu hỏi hữu ích nhất không phải chỉ là “đạt bao nhiêu phần trăm?”, mà còn là **“bộ kiểm thử đã chứng minh hành vi nào, và những lỗi quan trọng nào vẫn có thể lọt qua?”**
