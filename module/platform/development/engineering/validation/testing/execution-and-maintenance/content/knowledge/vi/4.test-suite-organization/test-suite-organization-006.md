# Quản lý test có tham số và định danh từng trường hợp dữ liệu

Một chức năng thường phải xử lý nhiều đầu vào: dữ liệu hợp lệ, dữ liệu thiếu, giá trị biên, trạng thái không được phép và những tổ hợp thuộc tính khác nhau. Nếu viết một hàm kiểm thử riêng cho từng bộ dữ liệu, test suite nhanh chóng phình to, khó bảo trì và khó biết các trường hợp có đang kiểm tra cùng một quy tắc hay không. Nếu gom tất cả dữ liệu vào một lần kiểm tra mà không định danh từng trường hợp, báo cáo lại khó chỉ ra chính xác bộ dữ liệu nào gây lỗi.

**Kiểm thử có tham số** (parameterized testing) cho phép thực thi cùng một cấu trúc kiểm tra với nhiều bộ đầu vào và kết quả mong đợi. Mỗi bộ dữ liệu nên có **mã định danh riêng, ổn định và có ý nghĩa**, để người đọc báo cáo biết chính xác trường hợp nào đã chạy, thất bại, được chạy lại hoặc liên kết với defect.

Trong vận hành kiểm thử, quản lý test có tham số không chỉ là đưa nhiều giá trị vào một annotation. Nhóm cần thiết kế dữ liệu, quy tắc chọn tổ hợp, định danh, nguồn dữ liệu, tính cô lập, báo cáo và cách tái hiện kết quả. Mục tiêu là tạo được bộ kiểm thử có thể mở rộng mà mỗi kết quả vẫn rõ ràng và truy vết được.

Sau bài học, người học có thể:

- Giải thích khi nào nên dùng kiểm thử có tham số và khi nào nên tách thành các test độc lập.
- Thiết kế bộ dữ liệu theo phân vùng tương đương, giá trị biên và rủi ro.
- Đặt mã định danh duy nhất, ổn định cho từng trường hợp dữ liệu.
- Tổ chức dữ liệu nội tuyến, dữ liệu từ file và dữ liệu được tạo có kiểm soát.
- Viết test có tham số bằng framework phù hợp và xác nhận kết quả riêng cho từng trường hợp.
- Quản lý dữ liệu khi chạy song song, retry, CI/CD và phân tích defect.
- Duy trì test suite tránh trùng lặp, bùng nổ tổ hợp và kết quả khó chẩn đoán.

## 1. Khái niệm và mục đích

### 1.1. Kiểm thử có tham số là gì?

Một test có tham số gồm một **mẫu kiểm thử** (test template) và một tập các **trường hợp dữ liệu** (test cases). Mẫu kiểm thử mô tả hành vi cần xác nhận; mỗi trường hợp cung cấp đầu vào, kết quả mong đợi và thông tin nhận diện riêng.

Ví dụ, cùng một quy tắc tính phí vận chuyển có thể được kiểm tra với các bộ dữ liệu:

| Case ID | Khối lượng (kg) | Khu vực | Phí mong đợi |
|---|---:|---|---:|
| `SHIP-001` | 0.5 | Nội thành | 20.000 |
| `SHIP-002` | 2.0 | Nội thành | 25.000 |
| `SHIP-003` | 0.5 | Ngoại thành | 35.000 |
| `SHIP-004` | 2.0 | Ngoại thành | 40.000 |

Mẫu kiểm thử gọi hàm tính phí và so sánh kết quả thực tế với phí mong đợi. Framework thực thi mẫu đó cho từng hàng dữ liệu. Nếu `SHIP-003` thất bại, báo cáo cần chỉ ra được đúng case này cùng đầu vào, kết quả mong đợi, kết quả thực tế và lần chạy tương ứng.

Kiểm thử có tham số phù hợp khi các trường hợp chia sẻ cùng một mục tiêu và cùng cấu trúc hành động, nhưng khác nhau ở dữ liệu hoặc kết quả mong đợi. Nó giúp giảm mã lặp, tăng độ bao phủ dữ liệu và làm rõ quy tắc đang được xác nhận.

### 1.2. Phân biệt test, test case, data set và test run

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Test template | Cấu trúc kiểm tra dùng chung | Kiểm tra tổng tiền của đơn hàng |
| Test case | Một trường hợp kiểm tra cụ thể, có mục tiêu và điều kiện rõ | Tổng tiền khi có mã giảm giá hợp lệ |
| Data set / parameter set | Bộ giá trị đầu vào và kết quả mong đợi của một lần áp dụng template | Số lượng 2, đơn giá 100.000, giảm 10%, tổng mong đợi 180.000 |
| Case ID | Mã ổn định nhận diện một trường hợp dữ liệu trong phạm vi đã quy định | `ORDER-TOTAL-004` |
| Test run | Một lần thực thi trên build, môi trường và cấu hình cụ thể | `RUN-STG-2026-12-11-021` |
| Test attempt | Một lần thử thực thi trong một test run, có thể là lần đầu hoặc retry | Attempt 1 thất bại, attempt 2 chạy lại |

Một test template có thể có nhiều Case ID. Cùng một Case ID có thể được chạy trong nhiều test run trên các build khác nhau. Vì vậy, Case ID không thay thế run ID và run ID cũng không thay thế định danh của trường hợp dữ liệu.

### 1.3. Lợi ích trong vận hành test suite

- **Giảm lặp mã:** một cấu trúc kiểm tra có thể áp dụng cho nhiều dữ liệu.
- **Mở rộng độ bao phủ:** dễ bổ sung trường hợp biên, trường hợp không hợp lệ và biến thể cấu hình.
- **Báo cáo chi tiết:** từng bộ dữ liệu có thể có trạng thái và bằng chứng riêng.
- **Tái hiện chính xác:** người khác có thể lấy Case ID, phiên bản dữ liệu và build để chạy lại.
- **Dễ bảo trì:** thay đổi cách thực thi chung tại một nơi, đồng thời quản lý dữ liệu theo cấu trúc thống nhất.
- **Hỗ trợ CI/CD:** có thể chạy theo nhóm, phân phối cho worker và chỉ chạy lại những case cần điều tra.

Các lợi ích chỉ xuất hiện khi mỗi trường hợp được quản lý tốt. Nếu dữ liệu không có mã ổn định, test có thể giảm số dòng mã nhưng lại làm báo cáo khó hiểu hơn.

## 2. Quyết định khi nào dùng test có tham số

Không phải mọi trường hợp đều nên gom vào một test có tham số. Trước khi áp dụng, hãy xác định các trường hợp có thực sự kiểm tra cùng một hành vi hay không.

### 2.1. Trường hợp phù hợp

Nên cân nhắc parameterized test khi:

- Cùng một quy tắc được kiểm tra với nhiều đầu vào và kết quả mong đợi khác nhau.
- Các bước chuẩn bị, thực thi và xác nhận có cấu trúc tương tự.
- Dữ liệu có thể mô tả thành bảng hoặc bản ghi có schema rõ.
- Mỗi trường hợp có thể thực thi và báo cáo độc lập.
- Thêm trường hợp mới không làm thay đổi ý nghĩa của mẫu kiểm thử.

Ví dụ: kiểm tra API xác thực dữ liệu ngày tháng với ngày hợp lệ, ngày không tồn tại, trường bị thiếu và định dạng sai. Các trường hợp đều kiểm tra cùng hợp đồng đầu vào của API.

### 2.2. Trường hợp nên tách test riêng

Nên tạo test độc lập khi:

- Các trường hợp có mục tiêu hoặc quy trình nghiệp vụ khác nhau.
- Một trường hợp cần setup, quyền truy cập hoặc môi trường khác hẳn các trường hợp còn lại.
- Kết quả cần xác nhận qua nhiều bước đặc thù, không thể biểu diễn rõ bằng cùng một mẫu.
- Một trường hợp cần tài nguyên, thời lượng hoặc chính sách retry riêng.
- Việc gom chung khiến tên test quá dài, điều kiện rẽ nhánh phức tạp hoặc báo cáo khó đọc.

Ví dụ, “đăng nhập bằng mật khẩu đúng” và “khôi phục mật khẩu qua email” có thể cùng thuộc nhóm xác thực, nhưng quy trình và điều kiện cần kiểm tra khác nhau. Không nên ép chúng vào một template chỉ để giảm số hàm test.

### 2.3. Dùng tham số ở mức phù hợp

Có thể tham số hóa ở nhiều cấp:

- **Tham số đầu vào của một hàm:** kiểm tra quy tắc nhỏ như tính thuế hoặc chuẩn hóa chuỗi.
- **Tham số của API hoặc service:** kiểm tra hợp đồng request/response với nhiều bộ dữ liệu.
- **Tham số của luồng UI:** kiểm tra cùng một luồng với một số vai trò hoặc dữ liệu đại diện.
- **Tham số môi trường/cấu hình:** chạy cùng kiểm tra trên các cấu hình được chọn, nếu việc so sánh có ý nghĩa.

Không nên nhân mọi biến thể môi trường với mọi biến thể dữ liệu theo mặc định. Hãy phân biệt tham số mô tả hành vi nghiệp vụ với tham số mô tả môi trường thực thi. Hai nhóm này có thể cần được quản lý và báo cáo riêng.

## 3. Thiết kế bộ dữ liệu có chủ đích

Chất lượng của parameterized test phụ thuộc nhiều vào cách chọn dữ liệu. Một danh sách dài nhưng chọn tùy tiện có thể tạo cảm giác bao phủ rộng mà vẫn bỏ sót điều kiện quan trọng.

### 3.1. Bắt đầu từ yêu cầu và quy tắc

Với mỗi quy tắc, ghi rõ:

1. Các trường đầu vào và kiểu dữ liệu.
2. Giá trị hoặc trạng thái được chấp nhận.
3. Giá trị hoặc trạng thái phải bị từ chối.
4. Quan hệ giữa các trường, chẳng hạn tổng phải bằng số lượng nhân đơn giá.
5. Giá trị biên và hành vi tại biên.
6. Kết quả mong đợi, bao gồm mã lỗi hoặc thông báo khi không hợp lệ.

Kết quả mong đợi cần được xác định độc lập với cách cài đặt. Nếu test gọi chính hàm đang kiểm tra để tính expected value, cùng một lỗi có thể xuất hiện ở cả hai phía và khiến test vẫn pass. Với quy tắc tính toán, hãy dùng công thức được xác nhận từ yêu cầu hoặc bảng kết quả đã được review.

### 3.2. Phân vùng tương đương

Phân vùng tương đương (equivalence partitioning) chia miền đầu vào thành các nhóm mà các giá trị trong cùng nhóm được kỳ vọng xử lý tương tự. Thay vì thử mọi giá trị, chọn một hoặc vài đại diện có lý do từ mỗi nhóm.

Ví dụ, trường `age` cho phép từ 18 đến 65:

| Phân vùng | Dữ liệu đại diện | Kết quả mong đợi |
|---|---:|---|
| Nhỏ hơn mức tối thiểu | 17 | Từ chối |
| Trong khoảng hợp lệ | 30 | Chấp nhận |
| Lớn hơn mức tối đa | 66 | Từ chối |
| Thiếu giá trị | `null` hoặc không gửi trường | Từ chối theo hợp đồng |
| Sai kiểu | `"thirty"` | Từ chối dữ liệu không đúng kiểu |

Không phải mọi API đều xử lý `null` và trường không tồn tại giống nhau. Cần ghi chúng thành các case riêng nếu hợp đồng quy định kết quả khác nhau.

### 3.3. Phân tích giá trị biên

Lỗi thường xuất hiện tại điểm chuyển giữa hợp lệ và không hợp lệ. Với miền tuổi 18–65, nên kiểm tra 17, 18, 19, 64, 65 và 66 nếu rủi ro hoặc độ phức tạp của quy tắc yêu cầu. Với số tiền, cần xác định độ chính xác, cách làm tròn, giá trị âm, 0 và giới hạn lớn nhất.

| Biên | Giá trị cần cân nhắc |
|---|---|
| Dưới biên | `min - 1` hoặc giá trị sát dưới biên |
| Tại biên dưới | `min` |
| Trên biên dưới | Giá trị hợp lệ sát `min` |
| Dưới biên trên | Giá trị hợp lệ sát `max` |
| Tại biên trên | `max` |
| Trên biên | `max + 1` hoặc giá trị sát trên biên |

Với kiểu số thực, ngày giờ hoặc dữ liệu có độ chính xác, cần xác định đơn vị nhỏ nhất có ý nghĩa thay vì mặc định cộng hoặc trừ một đơn vị nguyên.

### 3.4. Bảng quyết định và tổ hợp nhiều điều kiện

Khi kết quả phụ thuộc vào nhiều điều kiện, bảng quyết định giúp nhận diện tổ hợp có ý nghĩa. Ví dụ, quyền truy cập một tài liệu phụ thuộc vào vai trò và trạng thái tài liệu:

| Case ID | Vai trò | Trạng thái tài liệu | Kết quả mong đợi |
|---|---|---|---|
| `DOC-ACCESS-001` | Chủ sở hữu | Đang hoạt động | Cho phép đọc |
| `DOC-ACCESS-002` | Người được chia sẻ | Đang hoạt động | Cho phép đọc |
| `DOC-ACCESS-003` | Người ngoài | Đang hoạt động | Từ chối |
| `DOC-ACCESS-004` | Chủ sở hữu | Đã lưu trữ | Theo chính sách lưu trữ |
| `DOC-ACCESS-005` | Người được chia sẻ | Đã thu hồi quyền | Từ chối |

Nếu có nhiều tham số, tích Descartes có thể tạo số lượng tổ hợp rất lớn. Với 5 tham số, mỗi tham số có 4 giá trị, toàn bộ tổ hợp có thể lên tới \(4^5 = 1.024\) trường hợp. Chạy tất cả không phải lúc nào cũng cần thiết hoặc khả thi.

Có thể chọn tổ hợp theo:

- **Rủi ro:** ưu tiên các kết hợp có thể gây mất dữ liệu, sai quyền hoặc sai giao dịch.
- **Pairwise testing:** chọn tập hợp sao cho mọi cặp giá trị giữa hai tham số xuất hiện ít nhất một lần.
- **Decision table:** chọn các tổ hợp làm thay đổi kết quả theo quy tắc nghiệp vụ.
- **Boundary combinations:** kết hợp các giá trị sát biên ở những trường có quan hệ.
- **Lịch sử defect:** bổ sung các tổ hợp từng gây lỗi hoặc có thay đổi gần đây.

Pairwise giúp giảm số trường hợp trong một số bài toán, nhưng không thay thế phân tích quy tắc. Nếu lỗi chỉ xuất hiện khi ba điều kiện cùng xảy ra, cần có case bao phủ tổ hợp ba điều kiện đó.

### 3.5. Tránh dữ liệu trùng và dữ liệu không có giá trị

Hai case có đầu vào giống nhau và expected giống nhau thường là trùng lặp, trừ khi chúng đại diện cho hai ngữ cảnh hoặc trạng thái khác nhau. Ngược lại, hai case có cùng đầu vào nhưng expected khác nhau có thể chỉ ra dữ liệu sai hoặc quy tắc chưa được làm rõ.

Trước khi đưa dữ liệu vào suite, kiểm tra:

- Mỗi case có mục tiêu hoặc điều kiện khác biệt có ý nghĩa.
- Mỗi case có expected result cụ thể.
- Không có ID trùng trong phạm vi được quy định.
- Giá trị nằm đúng kiểu và schema.
- Dữ liệu có thể tạo lại và không phụ thuộc thứ tự chạy.
- Không chứa thông tin cá nhân hoặc secret ngoài chính sách.

## 4. Thiết kế định danh cho từng trường hợp dữ liệu

Định danh là phần cốt lõi để báo cáo và truy vết. Tên test hiển thị đẹp không đủ thay thế một mã case ổn định.

### 4.1. Phân biệt các loại mã

| Mã | Phạm vi | Ví dụ |
|---|---|---|
| Test ID | Mục tiêu hoặc mẫu kiểm thử | `TC-ORDER-TOTAL` |
| Case ID | Một trường hợp dữ liệu cụ thể | `ORDER-TOTAL-004` |
| Data set version | Phiên bản bộ dữ liệu được dùng | `checkout-cases-v3` |
| Run ID | Một lần thực thi toàn bộ hoặc một phần suite | `RUN-STG-2026-12-11-021` |
| Attempt | Lần thử của một case trong một run | `1`, `2` |
| Defect ID | Bản ghi lỗi được xác nhận | `DEF-392` |
| Build/commit | Phiên bản phần mềm được kiểm tra | `build-1842`, `7f3a2c1` |

Khóa truy vết của một kết quả có thể được hiểu là tổ hợp `Run ID + Test ID + Case ID + Attempt`. Tổ hợp này cho phép tìm đúng lần thực thi của một case trong một phiên bản và một đợt cụ thể.

### 4.2. Quy tắc đặt Case ID

Một Case ID tốt cần:

- Duy nhất trong phạm vi đã thống nhất, ví dụ trong một test suite hoặc một miền nghiệp vụ.
- Ổn định qua các lần chạy và khi sắp xếp lại dữ liệu.
- Ngắn, dễ đọc và thể hiện nhóm chức năng hoặc quy tắc.
- Không phụ thuộc vào vị trí hàng trong file, thứ tự tham số hoặc số thứ tự do framework tự sinh.
- Không chứa dữ liệu nhạy cảm hoặc giá trị đầu vào quá dài.
- Không tái sử dụng cho một ý nghĩa khác sau khi case cũ bị loại bỏ.

Ví dụ quy ước `DOMAIN-RULE-NNN`:

- `ORDER-TOTAL-001`
- `ORDER-TOTAL-002`
- `AUTH-ROLE-007`
- `DATE-VALID-004`

Nếu cần thay đổi ý nghĩa của một case đáng kể, nên tạo ID mới và giữ liên kết tới ID cũ trong lịch sử thay đổi. Không đổi ID chỉ vì chỉnh câu chữ hoặc sắp xếp lại file nếu mục tiêu và ý nghĩa của case không đổi.

### 4.3. ID kỹ thuật và tên hiển thị

Framework có thể tự tạo unique ID hoặc node ID cho một lần thực thi. ID kỹ thuật đó hữu ích cho runner, nhưng có thể thay đổi khi đổi tên hàm, cấu trúc module hoặc cách tổ chức tham số. Tên hiển thị (display name) giúp con người đọc báo cáo, nhưng cũng có thể được chỉnh sửa để dễ hiểu hơn.

Do đó, hãy lưu Case ID nghiệp vụ như một trường dữ liệu rõ ràng và đưa nó vào tên hiển thị hoặc metadata của báo cáo. Không giả định rằng display name hoặc vị trí `[0]`, `[1]` của tham số là định danh lâu dài.

### 4.4. Kiểm tra tính duy nhất của ID

Nếu dữ liệu được đọc từ CSV, JSON hoặc database, hãy xác thực ID trước khi chạy. Trùng ID có thể khiến báo cáo ghi đè, liên kết defect sai hoặc làm người điều tra chạy nhầm case.

Ví dụ kiểm tra dữ liệu bằng Python:

```python
def validate_case_ids(cases):
    seen = set()
    duplicates = []

    for case in cases:
        case_id = case["case_id"]
        if not case_id:
            raise ValueError("case_id must not be empty")
        if case_id in seen:
            duplicates.append(case_id)
        seen.add(case_id)

    if duplicates:
        values = ", ".join(sorted(set(duplicates)))
        raise ValueError(f"duplicate case_id: {values}")
```

Trong triển khai thực tế, cần kiểm tra thêm định dạng ID, trường bắt buộc, kiểu dữ liệu và phiên bản schema. Việc xác thực nên xảy ra trước khi thực thi test để lỗi dữ liệu không bị hiểu nhầm thành lỗi sản phẩm.

## 5. Tổ chức nguồn dữ liệu kiểm thử

Tùy quy mô và vòng đời dữ liệu, có thể đặt tham số ngay trong mã, trong file dữ liệu có phiên bản hoặc lấy từ một nguồn được quản lý. Chọn nguồn theo mức độ phức tạp, khả năng review và yêu cầu tái lập.

### 5.1. Dữ liệu nội tuyến

Phù hợp với số lượng case nhỏ, dữ liệu ngắn và ít thay đổi. Ưu điểm là người review nhìn thấy ngay dữ liệu cùng logic kiểm thử. Nhược điểm là file test có thể dài và việc cập nhật dữ liệu cần sửa mã.

Ví dụ:

```python
import pytest

CASES = [
    ("DATE-001", "2026-02-28", True),
    ("DATE-002", "2026-02-30", False),
    ("DATE-003", "", False),
]

@pytest.mark.parametrize(
    "case_id,value,expected",
    CASES,
    ids=[case[0] for case in CASES],
)
def test_date_input(case_id, value, expected):
    assert is_valid_date(value) is expected, f"case_id={case_id}"
```

Trong ví dụ, mỗi hàng có Case ID riêng. Pytest dùng các ID đó để phân biệt node của các tham số trong báo cáo. Tên hiển thị vẫn nên có đủ ngữ cảnh, còn Case ID được giữ như dữ liệu để log hoặc report có thể truy vết.

### 5.2. Dữ liệu từ CSV hoặc JSON

Phù hợp khi dữ liệu có nhiều hàng, được review riêng hoặc cần dùng chung giữa nhiều test. Nên đặt schema, encoding, quy tắc kiểu dữ liệu và phiên bản file rõ ràng.

Ví dụ CSV:

```csv
case_id,quantity,unit_price,discount_percent,expected_total
ORDER-TOTAL-001,1,100000,0,100000
ORDER-TOTAL-002,2,100000,10,180000
ORDER-TOTAL-003,1,100000,100,0
```

Ví dụ loader đơn giản:

```python
import csv

def load_cases(path):
    with open(path, newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))

    validate_case_ids(rows)
    required = {
        "case_id",
        "quantity",
        "unit_price",
        "discount_percent",
        "expected_total",
    }

    for row in rows:
        missing = required - row.keys()
        if missing:
            raise ValueError(f"missing columns: {sorted(missing)}")

    return rows
```

Loader minh họa mới kiểm tra các cột và ID. Mã thực tế cần chuyển kiểu có kiểm soát, kiểm tra giá trị hợp lệ, xử lý file rỗng và báo lỗi có dòng hoặc Case ID cụ thể.

JSON phù hợp hơn khi mỗi case có cấu trúc lồng nhau, ví dụ request body, danh sách quyền hoặc nhiều expected assertions. Dù dùng định dạng nào, mỗi bản ghi nên chứa Case ID và không dựa vào thứ tự phần tử để nhận diện.

### 5.3. Dữ liệu từ database hoặc API

Nguồn dữ liệu ngoài có thể hữu ích khi cần dữ liệu lớn hoặc được quản lý bởi một hệ thống khác. Tuy nhiên, dữ liệu thay đổi theo thời gian sẽ làm kết quả khó tái lập nếu không ghi lại phiên bản hoặc snapshot.

Khi dùng database hoặc API làm nguồn dữ liệu, cần xác định:

- Bản ghi được truy vấn theo khóa nào và có ổn định không.
- Dữ liệu được chốt theo snapshot, version hoặc thời điểm nào.
- Ai có quyền cập nhật và review dữ liệu.
- Cách xử lý khi nguồn không sẵn sàng.
- Cách bảo đảm dữ liệu không chứa thông tin nhạy cảm ngoài chính sách.
- Cách lưu lại bản sao hoặc tham chiếu đủ để tái hiện lần chạy.

Không nên để test phụ thuộc vào một bản ghi production có thể bị người dùng thay đổi. Ưu tiên fixture riêng, bản sao đã ẩn danh hoặc dữ liệu được seed có kiểm soát.

### 5.4. Dữ liệu sinh tự động

Sinh dữ liệu có thể mở rộng phạm vi và tìm ra trường hợp khó dự đoán, đặc biệt khi kết hợp property-based testing. Để kết quả tái lập, cần kiểm soát random seed, lưu seed cùng run ID và ghi nhận dữ liệu cụ thể của case thất bại.

Nếu công cụ tạo ra hàng nghìn đầu vào ngẫu nhiên, không nhất thiết mỗi giá trị đều là một test case được quản lý lâu dài. Hãy lưu seed, phiên bản generator và dữ liệu thu nhỏ (shrunk example) khi thất bại. Trường hợp đã phát hiện defect nên được chuyển thành một case hồi quy có ID ổn định.

## 6. Ví dụ triển khai bằng framework

### 6.1. Python với pytest

Ví dụ dưới đây dùng một cấu trúc dữ liệu có Case ID và truyền từng bản ghi vào cùng một test function:

```python
from dataclasses import dataclass
import pytest

@dataclass(frozen=True)
class TotalCase:
    case_id: str
    quantity: int
    unit_price: int
    discount_percent: int
    expected_total: int

CASES = [
    TotalCase("ORDER-TOTAL-001", 1, 100_000, 0, 100_000),
    TotalCase("ORDER-TOTAL-002", 2, 100_000, 10, 180_000),
    TotalCase("ORDER-TOTAL-003", 1, 100_000, 100, 0),
]

def unique_case_ids(cases):
    ids = [case.case_id for case in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("case_id values must be unique")
    return ids

@pytest.mark.parametrize(
    "case",
    CASES,
    ids=unique_case_ids(CASES),
)
def test_order_total(case):
    actual = calculate_total(
        quantity=case.quantity,
        unit_price=case.unit_price,
        discount_percent=case.discount_percent,
    )
    assert actual == case.expected_total, (
        f"case_id={case.case_id}; "
        f"expected={case.expected_total}; actual={actual}"
    )
```

Điểm quan trọng:

- `case_id` là dữ liệu nhận diện do nhóm quy định.
- `ids` giúp pytest hiển thị từng trường hợp trong node ID.
- Mỗi parameter set được báo cáo như một lần thực thi riêng của test.
- Thông báo assertion có Case ID và kết quả để log dễ truy vết.
- `frozen=True` giúp tránh vô tình sửa dữ liệu case trong lúc chạy.

Trong một suite lớn, nên đặt dữ liệu và hàm xác thực trong module hỗ trợ dùng chung. Cần bảo đảm ID duy nhất trong phạm vi suite, tránh trùng giữa các file được nạp vào cùng một test collection.

### 6.2. Java với JUnit Jupiter

JUnit Jupiter hỗ trợ `@ParameterizedTest` cùng các nguồn như `@ValueSource`, `@CsvSource`, `@MethodSource` và `@CsvFileSource`. Khi cần Case ID và nhiều trường dữ liệu, `@MethodSource` với một kiểu dữ liệu riêng thường dễ quản lý hơn.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import org.junit.jupiter.api.Named;

record TotalCase(
    String caseId,
    int quantity,
    long unitPrice,
    int discountPercent,
    long expectedTotal
) {}

class OrderTotalTest {
    static Stream<Named<TotalCase>> totalCases() {
        return Stream.of(
            new TotalCase("ORDER-TOTAL-001", 1, 100_000, 0, 100_000),
            new TotalCase("ORDER-TOTAL-002", 2, 100_000, 10, 180_000),
            new TotalCase("ORDER-TOTAL-003", 1, 100_000, 100, 0)
        ).map(testCase -> Named.of(testCase.caseId(), testCase));
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("totalCases")
    void calculatesOrderTotal(TotalCase testCase) {
        long actual = calculateTotal(
            testCase.quantity(),
            testCase.unitPrice(),
            testCase.discountPercent()
        );

        assertEquals(
            testCase.expectedTotal(),
            actual,
            () -> "case_id=" + testCase.caseId()
        );
    }
}
```

`Named` cung cấp tên hiển thị có ý nghĩa cho từng tham số. JUnit Platform còn có unique ID kỹ thuật cho node test trong lần chạy. Hai dạng này phục vụ các mục đích khác nhau; nên giữ `caseId` trong đối tượng dữ liệu để liên kết với báo cáo và defect một cách ổn định.

### 6.3. JavaScript với Jest

Jest hỗ trợ `test.each` để chạy cùng một test với nhiều bộ dữ liệu. Có thể dùng đối tượng có trường `caseId` và định dạng tên test để nhận diện:

```javascript
const cases = [
  {
    caseId: "ORDER-TOTAL-001",
    quantity: 1,
    unitPrice: 100000,
    discountPercent: 0,
    expectedTotal: 100000,
  },
  {
    caseId: "ORDER-TOTAL-002",
    quantity: 2,
    unitPrice: 100000,
    discountPercent: 10,
    expectedTotal: 180000,
  },
];

test.each(cases)("calculates total for $caseId", (testCase) => {
  const actual = calculateTotal(
    testCase.quantity,
    testCase.unitPrice,
    testCase.discountPercent,
  );

  expect(actual).toBe(testCase.expectedTotal);
});
```

Với dữ liệu phức tạp, có thể dùng `describe.each` để nhóm theo miền nghiệp vụ. Hãy xác thực tính duy nhất của `caseId` trước khi đăng ký test, đặc biệt khi nhiều file dữ liệu được ghép vào cùng một suite.

## 7. Quản lý vòng đời dữ liệu và tính cô lập

Parameterized test thường được chạy nhiều lần và có thể phân phối song song. Nếu các case cùng sửa một bản ghi, dùng chung tài khoản hoặc phụ thuộc vào thứ tự, kết quả có thể không ổn định.

### 7.1. Tạo dữ liệu độc lập cho từng case

Khi một test tạo hoặc cập nhật dữ liệu, dùng khóa riêng gắn với run và case. Ví dụ:

```text
test-data-key = <run-id>/<case-id>/<worker-id>
```

Khóa này giúp mỗi worker tạo đối tượng riêng và tránh va chạm khi chạy đồng thời. Nếu dữ liệu được chia sẻ có chủ đích, cần ghi rõ quy tắc đồng bộ và quyền sở hữu.

Không nên dùng timestamp đơn lẻ làm khóa nếu độ phân giải không đủ hoặc nhiều worker có thể tạo dữ liệu cùng thời điểm. Có thể kết hợp run ID, case ID và một suffix duy nhất được cấp bởi hệ thống test.

### 7.2. Setup và cleanup

Setup cần tạo đúng trạng thái ban đầu của case và có thể chạy lại an toàn. Cleanup phải được thực hiện kể cả khi assertion thất bại, bằng cơ chế teardown hoặc fixture của framework.

Một số nguyên tắc:

- Mỗi case tự khai báo dữ liệu và trạng thái cần thiết.
- Không dựa vào case chạy trước để tạo dữ liệu cho case chạy sau.
- Dùng transaction hoặc namespace riêng nếu phù hợp với hệ thống.
- Cleanup chỉ xóa dữ liệu do chính case tạo ra.
- Ghi lại ID đối tượng đã tạo để có thể điều tra khi cleanup thất bại.
- Nếu cleanup không thể hoàn tất, đánh dấu và xử lý dữ liệu tồn đọng theo quy trình.

### 7.3. Idempotency và retry

Một case được chạy lại sau thất bại phải tạo ra điều kiện tương đương. Nếu thao tác có tác động như tạo đơn hàng hoặc gửi thanh toán, cần dùng dữ liệu riêng hoặc cơ chế idempotency phù hợp để retry không tạo tác động trùng.

Không tự động ghi đè kết quả lần đầu bằng kết quả retry. Báo cáo nên giữ cả attempt ban đầu và attempt sau, kèm lý do retry. Nếu lần đầu fail và lần sau pass, cần xem xét khả năng flaky hoặc lỗi phụ thuộc trước khi kết luận case đã ổn định.

## 8. Báo cáo kết quả và truy vết từng case

Mục tiêu của định danh riêng là giúp báo cáo trả lời được: case nào chạy, với dữ liệu nào, trên build nào, ở môi trường nào và kết quả ra sao.

### 8.1. Thông tin cần lưu

| Nhóm | Trường thông tin gợi ý |
|---|---|
| Nhận diện | Test ID, Case ID, tên hiển thị, phiên bản data set |
| Lần chạy | Run ID, attempt, worker hoặc shard, thời điểm và thời lượng |
| Phần mềm | Build, commit, phiên bản service hoặc package |
| Môi trường | Environment, cấu hình, trình duyệt/thiết bị nếu liên quan |
| Dữ liệu | Tham chiếu fixture, seed, mã đối tượng; chỉ lưu giá trị cần thiết và đã lọc nhạy cảm |
| Kết quả | PASS, FAIL, BLOCKED, SKIPPED hoặc NOT RUN; expected và actual |
| Bằng chứng | Log, trace, ảnh, báo cáo và correlation ID |
| Truy vết | Requirement ID, defect ID, pull request hoặc thay đổi liên quan |

### 8.2. Ví dụ bản ghi kết quả

```yaml
run_id: RUN-STG-2026-12-11-021
test_id: TC-ORDER-TOTAL
case_id: ORDER-TOTAL-002
data_set_version: order-total-v3
attempt: 1
build: build-1842
commit: 7f3a2c1
environment: staging
input_summary:
  quantity: 2
  unit_price: 100000
  discount_percent: 10
expected: 180000
actual: 180000
status: PASS
duration_ms: 42
evidence:
  report: test-report.html
  correlation_id: run-021-order-total-002
```

Đây là cấu trúc minh họa. Hệ thống thực tế có thể lưu dữ liệu chi tiết trong report hoặc artifact riêng và chỉ giữ tham chiếu trong bản ghi tổng hợp. Không đưa token, thông tin cá nhân hoặc dữ liệu giao dịch thật vào báo cáo.

### 8.3. Báo cáo một kết quả cho mỗi data set

Nếu framework hỗ trợ báo cáo từng parameter set, hãy bảo đảm nó được cấu hình để xuất kết quả riêng. Nếu công cụ chỉ ghi một kết quả tổng cho cả nhóm, bổ sung log hoặc reporter để có thể nhận diện case thất bại.

Không nên chỉ ghi “test_order_total failed”. Báo cáo cần chỉ ra `ORDER-TOTAL-002`, dữ liệu đầu vào liên quan, expected, actual và vị trí assertion. Khi có nhiều case fail, cần phân biệt lỗi độc lập với lỗi chung do setup hoặc môi trường.

### 8.4. Liên kết với defect

Khi một case xác nhận lỗi sản phẩm, defect nên tham chiếu:

- Test ID và Case ID.
- Data set version và tham chiếu dữ liệu có thể tái tạo.
- Run ID, attempt, build và commit.
- Điều kiện môi trường và cấu hình.
- Expected result và actual result.
- Log, trace hoặc bằng chứng đã lọc dữ liệu nhạy cảm.

Nếu nhiều case thất bại do cùng một nguyên nhân, liên kết chúng với một defect gốc và ghi rõ các case bị ảnh hưởng. Nếu các case thất bại độc lập, không gộp chỉ vì cùng thuộc một template.

## 9. Tích hợp vào CI/CD và chạy song song

Parameterized test có thể tạo ra nhiều node thực thi. CI/CD cần quản lý cách phân phối, đặt tên artifact và thu thập kết quả sao cho không mất Case ID.

### 9.1. Chạy theo tầng

Có thể chia dữ liệu theo mức độ rủi ro và thời gian chạy:

- **Pull request:** các case nhanh, thiết yếu, tập trung vào quy tắc cốt lõi và giá trị biên quan trọng.
- **Build tích hợp:** tập case rộng hơn, nhiều phân vùng và tổ hợp có rủi ro.
- **Theo lịch hoặc trước phát hành:** tập dữ liệu mở rộng, nhiều cấu hình hoặc kiểm tra tương thích.
- **Điều tra defect:** chạy lại chính Case ID thất bại cùng data set version và điều kiện tương đương.

Việc chia tầng cần được định nghĩa trong suite hoặc pipeline. Không nên chọn dữ liệu theo thứ tự ngẫu nhiên hoặc vị trí hàng, vì thay đổi thứ tự có thể khiến một case quan trọng bị bỏ khỏi pull request.

### 9.2. Chạy song song và shard

Khi chia test cho nhiều worker, bảo đảm:

- Case ID không đổi giữa các shard.
- Dữ liệu được tạo riêng hoặc có cơ chế khóa phù hợp.
- Artifact và log có tên gắn với run ID, worker và case ID.
- Không có hai worker cùng cleanup một tài nguyên dùng chung.
- Kết quả được hợp nhất mà không làm mất thông tin từng case.
- Nếu một shard bị gián đoạn, có thể xác định case nào chưa chạy.

Không dùng số thứ tự shard hoặc index trong mảng làm Case ID. Shard chỉ mô tả cách phân phối một lần chạy, không mô tả ý nghĩa nghiệp vụ của test case.

### 9.3. Chạy lại một case cụ thể

Khả năng chạy lại một case thất bại giúp tiết kiệm thời gian điều tra. Pipeline hoặc runner nên hỗ trợ lọc theo Case ID hoặc node ID, đồng thời cho phép chỉ định build, môi trường và phiên bản dữ liệu.

Ví dụ lệnh minh họa với pytest:

```bash
pytest tests/test_order_total.py -k ORDER-TOTAL-002
```

Lệnh cụ thể phụ thuộc cách framework tạo node ID và cách đặt tên test. Cần xác nhận bộ lọc thực sự chọn đúng một case trước khi dùng trong quy trình vận hành. Khi chạy lại, tạo run ID hoặc attempt mới và giữ liên kết tới kết quả ban đầu.

### 9.4. Quản lý dữ liệu thay đổi theo thời gian

Khi data set thay đổi, cần ghi phiên bản hoặc commit của dữ liệu. Một Case ID có thể giữ nguyên khi dữ liệu được sửa nhẹ mà mục tiêu không đổi, nhưng kết quả cũ vẫn phải tham chiếu đúng data set version đã dùng. Nếu ý nghĩa hoặc điều kiện của case thay đổi đáng kể, tạo Case ID mới và liên kết với case cũ.

Không sửa trực tiếp file dữ liệu của một lần chạy đã được dùng làm bằng chứng mà không lưu lịch sử. Nên review thay đổi dữ liệu như thay đổi mã: có lý do, người sửa và phiên bản rõ ràng.

## 10. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng index của mảng làm ID | Đổi thứ tự dữ liệu làm đổi định danh | Đặt Case ID rõ ràng trong từng bản ghi |
| Dùng display name làm khóa duy nhất | Chỉnh câu chữ có thể phá liên kết lịch sử | Lưu Case ID riêng và dùng display name cho trình bày |
| Trùng Case ID | Báo cáo hoặc defect có thể trỏ nhầm trường hợp | Validate tính duy nhất trước khi chạy |
| Gom các hành vi khác nhau vào một template | Nhiều nhánh điều kiện, setup khó hiểu | Tách test theo mục tiêu và quy trình |
| Sinh toàn bộ tích Descartes | Suite quá lớn, chạy chậm và khó bảo trì | Chọn theo rủi ro, decision table và pairwise |
| Expected được tính bằng chính logic đang test | Lỗi có thể xuất hiện ở cả actual và expected | Dùng oracle độc lập hoặc dữ liệu đã review |
| Nhiều case dùng chung dữ liệu có thể thay đổi | Kết quả phụ thuộc thứ tự và gây flaky | Cô lập dữ liệu theo run/case/worker |
| Retry che mất lần fail đầu | Không nhận diện được flaky test | Lưu mọi attempt và phân tích nguyên nhân |
| Báo cáo chỉ có kết quả tổng | Không biết case nào gây lỗi | Xuất trạng thái và bằng chứng cho từng case |
| Thay đổi data set không có version | Không tái hiện được kết quả lịch sử | Version hóa dữ liệu và ghi trong run manifest |

## 11. Quy trình vận hành và checklist review

Một quy trình quản lý test có tham số có thể thực hiện theo các bước:

1. Xác định yêu cầu, quy tắc và hành vi cần kiểm tra.
2. Chọn phân vùng tương đương, giá trị biên và tổ hợp theo rủi ro.
3. Tạo test template có mục tiêu rõ, không chứa quá nhiều nhánh đặc thù.
4. Gán Case ID ổn định và xác thực tính duy nhất.
5. Chọn nguồn dữ liệu, schema và phiên bản.
6. Bảo đảm setup, cleanup và dữ liệu độc lập giữa các case.
7. Chạy thử trên môi trường kiểm thử và xác nhận report tách từng case.
8. Tích hợp vào CI/CD, quy định tầng chạy, shard và retry.
9. Liên kết kết quả với build, run, requirement và defect.
10. Review định kỳ các case trùng lặp, lỗi thời, flaky hoặc không còn giá trị.

Checklist review trước khi đưa bộ dữ liệu vào suite:

- [ ] Mỗi case có mục tiêu và expected result rõ ràng.
- [ ] Dữ liệu đại diện cho phân vùng, biên hoặc tổ hợp đã được phân tích.
- [ ] Case ID duy nhất, ổn định và không phụ thuộc thứ tự.
- [ ] Test template phù hợp với tất cả case trong nhóm.
- [ ] Schema và kiểu dữ liệu được xác thực trước khi chạy.
- [ ] Expected result được xác định độc lập với logic đang kiểm tra.
- [ ] Dữ liệu có thể tái tạo, được version hóa và không chứa thông tin nhạy cảm không cần thiết.
- [ ] Setup/cleanup an toàn khi chạy song song và retry.
- [ ] Report hiển thị riêng từng Case ID và từng attempt.
- [ ] Có thể chạy lại một case cụ thể với build và data set version tương ứng.
- [ ] Các thay đổi về dữ liệu và ID có lịch sử review.

## 12. Chỉ số giúp duy trì chất lượng bộ test có tham số

Chỉ số nên hỗ trợ quyết định bảo trì và cải thiện độ tin cậy. Không nên dùng số lượng case như thước đo duy nhất cho chất lượng.

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Số case theo quy tắc hoặc yêu cầu | Mức độ dữ liệu được tổ chức theo phạm vi | Tìm yêu cầu chưa có case hoặc có quá nhiều case trùng |
| Tỷ lệ case pass/fail/blocked | Tình trạng thực thi của từng bộ dữ liệu | Phân tích theo build, môi trường và Case ID |
| Tỷ lệ flaky theo Case ID | Độ ổn định của từng trường hợp | Ưu tiên xử lý case thay đổi kết quả không giải thích được |
| Thời gian chạy theo case | Chi phí thực thi và điểm nghẽn | Tối ưu dữ liệu, setup hoặc cách phân tầng |
| Tỷ lệ case không được chạy | Khoảng trống trong suite hoặc pipeline | Xem xét cấu hình chọn case và shard |
| Tỷ lệ defect được phát hiện theo nhóm dữ liệu | Giá trị của phân vùng và tổ hợp đã chọn | Bổ sung dữ liệu ở vùng rủi ro còn thiếu |
| Tỷ lệ ID trùng hoặc dữ liệu không hợp lệ | Chất lượng quản trị data set | Chặn collection sớm và sửa nguồn dữ liệu |

Một suite có hàng nghìn case nhưng nhiều dữ liệu trùng, expected yếu hoặc không thể tái hiện có thể kém hữu ích hơn một suite nhỏ có các case đại diện và định danh tốt. Hãy đánh giá số liệu cùng rủi ro sản phẩm và lịch sử lỗi.

## 13. Nguyên tắc cần ghi nhớ

- Dùng parameterized test khi nhiều dữ liệu cùng kiểm tra một hành vi và có thể chia sẻ cấu trúc thực thi.
- Chọn dữ liệu từ yêu cầu, phân vùng tương đương, giá trị biên, bảng quyết định và rủi ro.
- Mỗi bộ dữ liệu cần Case ID duy nhất, ổn định và độc lập với thứ tự hoặc vị trí trong file.
- Phân biệt Test ID, Case ID, data set version, Run ID và attempt.
- Giữ expected result độc lập với logic đang kiểm tra.
- Quản lý schema, nguồn dữ liệu, phiên bản, seed và khả năng tái tạo.
- Cô lập dữ liệu theo case và worker; setup/cleanup phải an toàn khi chạy lại.
- Báo cáo riêng từng case và lưu mọi attempt để phân tích flaky test.
- Liên kết case với yêu cầu, build, run, bằng chứng và defect.
- Review định kỳ để loại bỏ dữ liệu trùng, lỗi thời và tổ hợp không còn giá trị.

Khi test có tham số được thiết kế cùng định danh ổn định, test suite có thể mở rộng số lượng dữ liệu mà vẫn giữ được khả năng đọc, chẩn đoán và truy vết. Mỗi lần thực thi trở thành một bằng chứng cụ thể gắn với đúng quy tắc, bộ dữ liệu, phiên bản phần mềm và điều kiện môi trường.
