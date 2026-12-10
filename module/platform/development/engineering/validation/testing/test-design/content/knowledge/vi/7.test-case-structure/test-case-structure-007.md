# Tách test case trừu tượng khỏi dữ liệu thực thi cụ thể

Một test case cần mô tả được hành vi cần kiểm chứng, nhưng không phải lúc nào logic kiểm thử cũng nên gắn chặt với một bộ dữ liệu cố định. Nếu mỗi giá trị đầu vào đều được viết thành một test case hoàn toàn riêng, nhóm dễ tạo nhiều nội dung lặp lại và khó cập nhật khi quy tắc thay đổi. Ngược lại, nếu chỉ viết một mô tả chung mà không chỉ rõ dữ liệu sẽ chạy, test case có thể không tái hiện được.

Cách thiết kế hữu ích là tách **test case trừu tượng** (*abstract test case*) khỏi **test case cụ thể** (*concrete test case*). Test case trừu tượng mô tả quy tắc, điều kiện và hành vi cần kiểm chứng bằng biến hoặc ràng buộc dữ liệu. Test case cụ thể thay các biến đó bằng dữ liệu xác định, tiền điều kiện có thể chuẩn bị và kết quả mong đợi có thể đối chiếu trong một lần thực thi.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, việc tách hai lớp này giúp chuyển yêu cầu thành test case có đầu vào, kỳ vọng và khả năng truy vết rõ ràng. Nó cũng hỗ trợ phân lớp tương đương, giá trị biên, bảng quyết định và kiểm thử theo rủi ro: logic được giữ ổn định ở mức quy tắc, còn dữ liệu có thể thay đổi để kiểm tra các trường hợp đại diện.

## 1. Phân biệt test condition, test case trừu tượng và test case cụ thể

Các thuật ngữ liên quan nhưng phục vụ những mục đích khác nhau:

- **Test condition:** khía cạnh hoặc quy tắc cần kiểm chứng, ví dụ “từ chối đăng ký khi khóa học đã đóng”.
- **Test case trừu tượng:** mô tả cách kiểm chứng điều kiện bằng dữ liệu tổng quát, biến, miền giá trị hoặc ràng buộc, ví dụ “với một người học đủ điều kiện và một khóa học đã đóng, thao tác đăng ký phải bị từ chối và không giữ chỗ”.
- **Test case cụ thể:** một lần áp dụng test case trừu tượng với dữ liệu xác định, ví dụ người học `learner-104`, khóa học `course-closed-02`, trạng thái khóa học `CLOSED`; kết quả mong đợi là từ chối và số chỗ không đổi.
- **Test data:** dữ liệu được dùng để thiết lập tiền điều kiện, thực hiện thao tác và kiểm tra kết quả. Dữ liệu có thể được ghi trực tiếp trong test case cụ thể hoặc tham chiếu tới fixture, bản ghi hay bộ dữ liệu đã chuẩn bị.
- **Test execution:** một lần chạy test case cụ thể trên một phiên bản phần mềm và môi trường xác định, kèm kết quả thực tế và bằng chứng.

Mối quan hệ có thể hình dung như sau:

```mermaid
flowchart TD
    A["Yêu cầu và quy tắc nghiệp vụ"] --> B["Test condition"]
    B --> C["Test case trừu tượng<br/>Biến, ràng buộc, hành vi"]
    C --> D["Bộ dữ liệu và tiền điều kiện"]
    D --> E["Test case cụ thể<br/>Giá trị xác định, bước, kỳ vọng"]
    E --> F["Lần thực thi<br/>Môi trường, phiên bản, kết quả"]
    F --> G["Bằng chứng và trạng thái đạt/không đạt"]
```

Test case trừu tượng trả lời “cần kiểm tra quy tắc nào và cấu trúc tình huống ra sao?”. Test case cụ thể trả lời “chạy với dữ liệu nào và kỳ vọng chính xác là gì?”. Hai lớp cần liên kết được với nhau để từ một kết quả thực thi có thể lần ngược về quy tắc nguồn.

## 2. Test case trừu tượng chứa những gì?

Test case trừu tượng không phải một tiêu đề chung chung hoặc một mẫu trống. Nó cần mô tả đủ logic để có thể tạo ra nhiều trường hợp cụ thể mà vẫn giữ cùng mục tiêu kiểm chứng.

Thông tin thường gồm:

1. **ID và mục tiêu:** mã ổn định cùng hành vi cần xác minh.
2. **Liên kết nguồn:** yêu cầu, quy tắc, tiêu chí chấp nhận hoặc mô hình liên quan.
3. **Tiền điều kiện tổng quát:** trạng thái, quyền, cấu hình hoặc quan hệ dữ liệu phải có.
4. **Tham số và ràng buộc:** biến đầu vào, kiểu dữ liệu, miền hợp lệ, lớp tương đương hoặc điều kiện biên.
5. **Thao tác:** hành động hoặc sự kiện cần thực hiện.
6. **Kết quả mong đợi dạng quy tắc:** trạng thái, phản hồi, dữ liệu và tác động phụ phải xảy ra.
7. **Mục tiêu bao phủ và rủi ro:** lý do chọn lớp dữ liệu hoặc tình huống.

Ví dụ trừu tượng:

```text
ID: ENR-AB-04
Mục tiêu: Từ chối đăng ký khi khóa học đã đóng
Nguồn: RULE-ENR-02
Tiền điều kiện:
  - Người học có tài khoản đang hoạt động.
  - Người học đáp ứng điều kiện tiên quyết.
  - Khóa học ở trạng thái CLOSED.
Thao tác: Người học gửi yêu cầu đăng ký khóa học.
Kết quả mong đợi:
  - Yêu cầu bị từ chối theo hợp đồng nghiệp vụ.
  - Không tạo đăng ký mới.
  - Số chỗ còn lại không thay đổi.
Biến dữ liệu: learner, course, course_status, prerequisite_status
```

Mô tả này chưa chỉ định mã người học, mã khóa học hay mã lỗi cụ thể. Đó là chủ ý: các giá trị ấy sẽ được cung cấp ở từng test case cụ thể hoặc qua bộ dữ liệu. Tuy nhiên, các điều kiện ảnh hưởng tới hành vi và các hậu điều kiện cần kiểm tra đã được nêu rõ.

## 3. Test case cụ thể chứa những gì?

Test case cụ thể là một tình huống đủ chi tiết để người khác có thể chuẩn bị và chạy lại. Nó cần thay các biến trừu tượng bằng giá trị xác định hoặc tham chiếu dữ liệu có thể tái tạo.

Thông tin thường gồm:

- ID của test case cụ thể và ID test case trừu tượng cha.
- Môi trường hoặc cấu hình cần thiết nếu ảnh hưởng đến kết quả.
- ID bản ghi, tài khoản, khóa học hoặc fixture cần chuẩn bị.
- Giá trị đầu vào cụ thể, bao gồm đơn vị, định dạng và trạng thái.
- Các bước thực hiện theo thứ tự.
- Kết quả mong đợi cụ thể, gồm phản hồi và tác động dữ liệu.
- Bằng chứng cần thu thập và trạng thái thực thi.

Ví dụ cụ thể từ `ENR-AB-04`:

| Trường | Giá trị |
|---|---|
| ID | ENR-C-041 |
| Test case trừu tượng | ENR-AB-04 |
| Môi trường | `test-staging-v2` |
| Người học | `learner-104`, tài khoản `ACTIVE` |
| Điều kiện tiên quyết | `COMPLETED` |
| Khóa học | `course-closed-02`, trạng thái `CLOSED` |
| Số chỗ trước thao tác | 8 |
| Thao tác | Gửi yêu cầu đăng ký `course-closed-02` bằng `learner-104` |
| Kết quả mong đợi | API từ chối theo mã lỗi được hợp đồng quy định; không có bản ghi đăng ký mới; số chỗ vẫn là 8 |
| Bằng chứng | Phản hồi API, truy vấn đăng ký theo người học/khóa học, số chỗ trước và sau |

Mã lỗi cụ thể trong dự án thật phải lấy từ hợp đồng API hoặc tiêu chí chấp nhận. Không nên tự đặt mã lỗi trong test case nếu nguồn chưa xác định.

## 4. Vì sao cần tách logic và dữ liệu?

### Giảm lặp và giữ logic nhất quán

Nếu 20 bộ dữ liệu cùng kiểm tra quy tắc “từ chối khi khóa học đã đóng”, việc sao chép 20 test case gần như giống nhau làm tăng chi phí bảo trì. Khi quy tắc thay đổi, người viết có thể cập nhật thiếu một vài bản sao.

Với cách tách trừu tượng và cụ thể, quy tắc được mô tả một lần. Nhiều bộ dữ liệu cụ thể tham chiếu cùng test case trừu tượng. Khi thay đổi kỳ vọng, nhóm có thể cập nhật logic gốc rồi xem xét những trường hợp cụ thể bị ảnh hưởng.

### Kiểm tra nhiều lớp dữ liệu có hệ thống

Test case trừu tượng có thể chỉ rõ cần đại diện cho lớp hợp lệ, lớp không hợp lệ, điểm biên hoặc tổ hợp điều kiện nào. Các test case cụ thể cung cấp giá trị thật cho từng lớp.

Ví dụ, với số lượng đăng ký hợp lệ từ 1 đến 30:

| Lớp hoặc điểm biên | Giá trị cụ thể | Kỳ vọng |
|---|---:|---|
| Dưới biên | 0 | Từ chối |
| Biên dưới | 1 | Chấp nhận |
| Bên trong miền | 12 | Chấp nhận |
| Biên trên | 30 | Chấp nhận |
| Trên biên | 31 | Từ chối |

Test case trừu tượng có thể định nghĩa một quy tắc bao phủ biên; các test case cụ thể cung cấp `0`, `1`, `12`, `30`, `31` để thực thi.

### Hỗ trợ thay đổi dữ liệu mà không thay đổi mục tiêu

Khi dữ liệu thay đổi theo môi trường, nhóm vẫn có thể giữ mục tiêu kiểm thử. Ví dụ, mã tài khoản ở staging khác với mã tài khoản ở môi trường tích hợp, nhưng test case trừu tượng vẫn kiểm tra cùng quy tắc. Chỉ phần liên kết dữ liệu hoặc fixture cần thay đổi nếu hợp đồng hành vi không đổi.

### Làm rõ phạm vi và truy vết

Tách hai lớp giúp phân biệt một quy tắc có được kiểm tra hay chưa với việc đã chạy bao nhiêu bộ dữ liệu cụ thể. Một test case trừu tượng có thể có nhiều lần thực thi, mỗi lần dùng một dữ liệu hoặc môi trường khác nhau. Báo cáo cần giữ được liên kết giữa cả ba: yêu cầu nguồn, test case trừu tượng và test case cụ thể.

## 5. Ví dụ đầy đủ: đăng ký khóa học

Giả sử quy tắc nghiệp vụ đã được xác nhận như sau:

- Người học phải có tài khoản đang hoạt động.
- Khóa học phải ở trạng thái `OPEN`.
- Người học phải hoàn thành điều kiện tiên quyết.
- Khóa học phải còn ít nhất một chỗ.
- Khi đủ điều kiện, hệ thống tạo đăng ký `PENDING_PAYMENT` và giữ một chỗ.
- Khi không đủ điều kiện, hệ thống từ chối và không thay đổi dữ liệu đăng ký hoặc số chỗ.

### Một test case trừu tượng cho đường đi thành công

```text
ID: ENR-AB-01
Mục tiêu: Tạo đăng ký khi tất cả điều kiện đều hợp lệ
Nguồn: RULE-ENR-01
Tiền điều kiện:
  learner.status = ACTIVE
  learner.prerequisite = COMPLETED
  course.status = OPEN
  course.available_seats >= 1
Thao tác:
  learner gửi yêu cầu đăng ký course
Kết quả mong đợi:
  - Tạo đúng một đăng ký cho cặp learner/course.
  - enrollment.status = PENDING_PAYMENT.
  - course.available_seats giảm đúng 1.
Ràng buộc dữ liệu:
  learner_id và course_id phải là hai thực thể tồn tại.
  Không có đăng ký đang hoạt động trùng cặp learner/course.
```

### Hai test case cụ thể cho cùng logic

| Trường | ENR-C-001 | ENR-C-002 |
|---|---|---|
| Test case trừu tượng | ENR-AB-01 | ENR-AB-01 |
| Người học | `learner-101` | `learner-205` |
| Trạng thái tài khoản | `ACTIVE` | `ACTIVE` |
| Điều kiện tiên quyết | `COMPLETED` | `COMPLETED` |
| Khóa học | `course-open-01` | `course-open-07` |
| Trạng thái khóa học | `OPEN` | `OPEN` |
| Số chỗ trước | 5 | 1 |
| Kết quả mong đợi | Tạo `PENDING_PAYMENT`; còn 4 chỗ | Tạo `PENDING_PAYMENT`; còn 0 chỗ |

Hai test case cụ thể kiểm tra cùng một quy tắc nhưng dữ liệu khác nhau. Trường hợp thứ hai đồng thời kiểm tra việc đăng ký chỗ cuối cùng. Nếu muốn cô lập mục tiêu “chỗ cuối cùng”, có thể tạo một test case trừu tượng riêng hoặc đánh dấu rõ đây là một mục tiêu bao phủ bổ sung.

### Test case trừu tượng cho điều kiện không hợp lệ

```text
ID: ENR-AB-02
Mục tiêu: Từ chối đăng ký khi tài khoản người học không hoạt động
Nguồn: RULE-ENR-03
Tiền điều kiện:
  learner.status thuộc lớp không hoạt động.
  Các điều kiện còn lại đều hợp lệ.
Thao tác:
  learner gửi yêu cầu đăng ký course.
Kết quả mong đợi:
  - Yêu cầu bị từ chối theo hợp đồng.
  - Không tạo bản ghi đăng ký.
  - Số chỗ không thay đổi.
```

Việc yêu cầu các điều kiện còn lại đều hợp lệ giúp cô lập nguyên nhân từ chối. Nếu tất cả điều kiện cùng sai, kết quả vẫn có thể bị từ chối nhưng không chứng minh được hệ thống đã xử lý đúng riêng quy tắc tài khoản.

## 6. Liên hệ với phân lớp tương đương và giá trị biên

Phân lớp tương đương xác định các nhóm dữ liệu có cùng cách xử lý; phân tích giá trị biên xác định các điểm cần kiểm tra sát giới hạn. Test case trừu tượng ghi lại lớp hoặc biên cần bao phủ, còn test case cụ thể chọn giá trị đại diện.

Ví dụ, trường `available_seats` là số nguyên không âm:

| Test case trừu tượng | Ràng buộc dữ liệu cụ thể | Kết quả mong đợi |
|---|---|---|
| ENR-AB-SEAT-01: Còn nhiều hơn một chỗ | `available_seats = 4` | Đăng ký thành công; còn 3 chỗ |
| ENR-AB-SEAT-02: Còn đúng một chỗ | `available_seats = 1` | Đăng ký thành công; còn 0 chỗ |
| ENR-AB-SEAT-03: Hết chỗ | `available_seats = 0` | Từ chối; số chỗ vẫn bằng 0 |
| ENR-AB-SEAT-04: Số chỗ âm | `available_seats = -1` nếu dữ liệu có thể được nạp hoặc kiểm tra qua lớp phù hợp | Từ chối hoặc báo lỗi dữ liệu theo hợp đồng; không tạo đăng ký |

Các giá trị cụ thể nên được chọn theo miền đầu vào thực tế và mức kiểm thử. Nếu API không cho phép gửi `available_seats` trực tiếp vì đây là dữ liệu nội bộ, hãy chuẩn bị trạng thái qua fixture hoặc dữ liệu nền. Không nên ép một giá trị không thể nhập qua giao diện vào test case giao diện; hãy chọn đúng lớp kiểm thử có thể tạo trạng thái đó.

## 7. Liên hệ với bảng quyết định và chuyển trạng thái

### Từ bảng quyết định đến các bộ dữ liệu cụ thể

Khi hành vi phụ thuộc vào nhiều điều kiện, test case trừu tượng có thể tương ứng với từng quy tắc trong bảng quyết định. Mỗi quy tắc xác định điều kiện nào đúng, điều kiện nào sai hoặc không ảnh hưởng, cùng hành động mong đợi.

| Điều kiện | R1 | R2 | R3 | R4 |
|---|:---:|:---:|:---:|:---:|
| Tài khoản hoạt động | Có | Không | Có | Có |
| Khóa học mở | Có | – | Không | Có |
| Còn chỗ | Có | – | – | Không |
| **Hành động** | Tạo đăng ký | Từ chối | Từ chối | Từ chối |

Từ bảng này có thể tạo các test case trừu tượng `ENR-AB-R1` đến `ENR-AB-R4`, rồi gắn dữ liệu cụ thể cho từng quy tắc. Dấu `–` có nghĩa điều kiện không ảnh hưởng trong quy tắc đang xét; dữ liệu thực thi vẫn cần có giá trị hợp lệ nếu hệ thống yêu cầu trường đó tồn tại.

Không nên coi mọi tổ hợp nhị phân là một test case bắt buộc nếu nhiều tổ hợp không thể xảy ra hoặc không tạo ra hành vi khác biệt. Cần ghi lại lý do rút gọn và xác nhận với chủ sở hữu nghiệp vụ khi quy tắc quan trọng.

### Từ mô hình trạng thái đến chuỗi dữ liệu thực thi

Với đối tượng có vòng đời, test case trừu tượng có thể mô tả một chuyển đổi hoặc chuỗi chuyển đổi. Test case cụ thể phải chuẩn bị trạng thái ban đầu và sự kiện thực tế.

```mermaid
stateDiagram-v2
    [*] --> PENDING_PAYMENT: Đăng ký hợp lệ
    PENDING_PAYMENT --> CONFIRMED: Thanh toán thành công
    PENDING_PAYMENT --> CANCELLED: Thất bại hoặc hết hạn
    CONFIRMED --> COMPLETED: Hoàn thành khóa học
```

Ví dụ trừu tượng `ENR-AB-STATE-02` có thể kiểm tra “khi đăng ký đang `PENDING_PAYMENT` nhận xác nhận thanh toán hợp lệ, trạng thái chuyển sang `CONFIRMED` và không tạo đăng ký thứ hai”. Hai test case cụ thể có thể dùng hai mã đăng ký khác nhau, hai giao dịch thử khác nhau nhưng cùng áp dụng một logic chuyển trạng thái. Nếu cần kiểm tra sự kiện lặp hoặc sự kiện đến muộn, đó là mục tiêu rủi ro riêng và nên được mô tả rõ.

## 8. Dùng bảng dữ liệu và kiểm thử hướng dữ liệu

Kiểm thử hướng dữ liệu (*data-driven testing*) dùng cùng một logic kiểm thử với nhiều bộ dữ liệu. Đây là cách thực thi phổ biến khi một test case trừu tượng có nhiều trường hợp cụ thể.

Ví dụ bảng dữ liệu:

| Case ID | learner_status | course_status | prerequisite | seats | expected |
|---|---|---|---|---:|---|
| ENR-D-01 | ACTIVE | OPEN | COMPLETED | 5 | ACCEPT |
| ENR-D-02 | SUSPENDED | OPEN | COMPLETED | 5 | REJECT |
| ENR-D-03 | ACTIVE | CLOSED | COMPLETED | 5 | REJECT |
| ENR-D-04 | ACTIVE | OPEN | INCOMPLETE | 5 | REJECT |
| ENR-D-05 | ACTIVE | OPEN | COMPLETED | 0 | REJECT |

Mỗi dòng là một trường hợp dữ liệu cụ thể. Cột `expected` biểu diễn kết quả đã được xác định từ quy tắc, không phải kết quả thực tế sau khi chạy. Bộ kiểm thử đọc từng dòng, chuẩn bị dữ liệu, thực hiện thao tác và so sánh kết quả.

Minh họa cách tổ chức kiểm thử hướng dữ liệu bằng Python:

```python
cases = [
    {
        "case_id": "ENR-D-01",
        "learner_status": "ACTIVE",
        "course_status": "OPEN",
        "prerequisite": "COMPLETED",
        "seats": 5,
        "expected": "ACCEPT",
    },
    {
        "case_id": "ENR-D-05",
        "learner_status": "ACTIVE",
        "course_status": "OPEN",
        "prerequisite": "COMPLETED",
        "seats": 0,
        "expected": "REJECT",
    },
]

for case in cases:
    result = run_enrollment_scenario(case)
    assert result.outcome == case["expected"]
```

Đây là mã minh họa, không phải chương trình có thể chạy trực tiếp trong một dự án cụ thể. Hàm `run_enrollment_scenario` đại diện cho phần chuẩn bị dữ liệu, gọi chức năng và thu thập kết quả. Trong kiểm thử thực tế, mỗi dòng cần tạo trạng thái độc lập và lưu `case_id` vào báo cáo để xác định chính xác trường hợp nào đạt hoặc thất bại.

### Khi nào nên dùng Scenario Outline hoặc tham số hóa?

Sử dụng Scenario Outline, bảng tham số hoặc `pytest.parametrize` khi:

- Nhiều trường hợp cùng kiểm tra một quy tắc.
- Các bước thực hiện gần như giống nhau.
- Chỉ một số giá trị đầu vào hoặc kết quả mong đợi thay đổi.
- Mỗi bộ dữ liệu có thể chạy độc lập và tạo báo cáo riêng.

Tách thành test case riêng khi:

- Mục tiêu kiểm chứng khác nhau.
- Tiền điều kiện hoặc chuỗi thao tác khác đáng kể.
- Kết quả mong đợi cần giải thích theo các quy tắc khác nhau.
- Một trường hợp có rủi ro hoặc bằng chứng riêng cần theo dõi độc lập.

Không nên gom tất cả dữ liệu vào một bài kiểm thử lớn nếu khi thất bại không thể biết quy tắc nào đã sai.

## 9. Quản lý dữ liệu thực thi

Tách logic và dữ liệu giúp tái sử dụng, nhưng dữ liệu thực thi vẫn cần được quản lý cẩn thận để test có thể tái hiện.

### Chọn cách lưu dữ liệu

Tùy quy mô và công cụ, dữ liệu có thể được:

- Khai báo trực tiếp trong test case cụ thể khi bộ dữ liệu nhỏ và ít thay đổi.
- Lưu trong bảng CSV, JSON hoặc fixture khi có nhiều biến thể cùng cấu trúc.
- Tạo qua factory hoặc builder khi dữ liệu có nhiều quan hệ và cần sinh trạng thái nhất quán.
- Tham chiếu tới bản ghi đã chuẩn bị sẵn khi môi trường kiểm thử có bộ dữ liệu ổn định.
- Tạo động trong lúc chạy khi cần ID duy nhất hoặc kiểm thử tính đồng thời; khi đó cần lưu lại giá trị đã sinh để tái hiện.

Không nên dùng một bộ dữ liệu dùng chung có thể bị nhiều test case sửa đồng thời nếu điều đó gây phụ thuộc thứ tự chạy. Với dữ liệu tạo động, cần ghi lại seed, ID hoặc thông tin đủ để tái tạo khi test thất bại.

### Dữ liệu và môi trường là hai yếu tố khác nhau

Dữ liệu xác định trạng thái nghiệp vụ được kiểm tra; môi trường xác định nơi và cấu hình mà test chạy. Ví dụ, `learner-104` là dữ liệu, còn `test-staging-v2` là môi trường. Không nên trộn các thông tin này thành một biến khó hiểu.

Một test case cụ thể nên ghi các cấu hình có ảnh hưởng đến kết quả, chẳng hạn múi giờ, ngôn ngữ, loại tiền, feature flag hoặc phiên bản API. Nếu cấu hình thay đổi mà không được ghi nhận, hai lần chạy cùng dữ liệu vẫn có thể cho kết quả khác nhau.

### Tạo dữ liệu theo nhu cầu và dọn dẹp sau chạy

Khi có thể, hãy tạo dữ liệu chỉ dành cho test case ngay trước khi chạy và dọn dẹp sau đó. Nếu cần kiểm tra lịch sử hoặc trạng thái tồn tại lâu dài, hãy dùng fixture có quy trình quản lý rõ. Việc dọn dẹp phải an toàn và không xóa dữ liệu thuộc test case khác.

Với dữ liệu chứa thông tin cá nhân hoặc dữ liệu nhạy cảm, chỉ dùng dữ liệu giả lập hoặc dữ liệu đã được phép sử dụng và giảm thiểu trường thông tin cần thiết. Không đưa mật khẩu, token, thông tin định danh thật hoặc bí mật môi trường vào tệp dữ liệu kiểm thử được chia sẻ rộng rãi.

## 10. Đặt ID và truy vết giữa các lớp

ID giúp nhận diện ổn định từng đối tượng. Nên phân biệt:

- **Requirement ID:** mã yêu cầu hoặc quy tắc nguồn.
- **Abstract test case ID:** mã logic kiểm thử tái sử dụng.
- **Concrete test case ID:** mã một bộ dữ liệu và tình huống xác định.
- **Execution ID:** mã của một lần chạy trên phiên bản và môi trường cụ thể.

Ví dụ:

| Loại | ID ví dụ | Ý nghĩa |
|---|---|---|
| Yêu cầu | RULE-ENR-01 | Chỉ người học đủ điều kiện mới đăng ký được |
| Test case trừu tượng | ENR-AB-01 | Kiểm tra đăng ký khi mọi điều kiện hợp lệ |
| Test case cụ thể | ENR-C-001 | Chạy với learner-101 và course-open-01 |
| Lần thực thi | RUN-2026-12-10-045 | Lần chạy ENR-C-001 trên phiên bản cụ thể |

Không nên dùng ID thực thi làm ID test case vì mỗi lần chạy có thể tạo một kết quả mới. Cũng không nên thay ID test case khi chỉ thay dữ liệu nếu mục tiêu logic vẫn giữ nguyên; hãy tạo ID cụ thể riêng và giữ liên kết tới test case trừu tượng.

Ma trận truy vết có thể thể hiện quan hệ một-nhiều:

| Requirement | Abstract test case | Concrete test cases | Execution records |
|---|---|---|---|
| RULE-ENR-01 | ENR-AB-01 | ENR-C-001, ENR-C-002 | RUN-...-045, RUN-...-046 |
| RULE-ENR-03 | ENR-AB-02 | ENR-C-041, ENR-C-042 | RUN-...-051, RUN-...-052 |

Nhờ đó, khi quy tắc thay đổi, nhóm có thể xác định test case trừu tượng cần cập nhật và tất cả dữ liệu cụ thể cần đánh giá lại. Khi một lần chạy thất bại, nhóm có thể xác định đúng bộ dữ liệu và phiên bản gây ra kết quả đó.

## 11. Kiểm soát số lượng tổ hợp dữ liệu

Khi một test case có nhiều biến, số tổ hợp có thể tăng nhanh. Ví dụ, nếu có 4 điều kiện và mỗi điều kiện có 3 giá trị, kiểm tra toàn bộ tổ hợp cần `3^4 = 81` bộ dữ liệu. Với 8 điều kiện, con số có thể tăng đáng kể.

Không phải lúc nào cũng cần kiểm tra toàn bộ tổ hợp. Có thể lựa chọn theo:

- Phân lớp tương đương và giá trị biên để chọn đại diện có ý nghĩa.
- Bảng quyết định để bao phủ các quy tắc tạo hành vi khác nhau.
- Bao phủ cặp (*pairwise*) khi tương tác giữa từng cặp tham số là rủi ro chính và phương pháp này phù hợp.
- Kiểm thử theo rủi ro để ưu tiên tổ hợp có tác động cao hoặc có khả năng xảy ra lớn.
- Kiểm tra toàn bộ tổ hợp cho phần nhỏ nhưng quan trọng, khi tính đầy đủ là yêu cầu bắt buộc.

Pairwise không bảo đảm phát hiện lỗi chỉ xuất hiện khi ba hoặc nhiều điều kiện kết hợp. Vì vậy, với quy tắc tài chính, phân quyền hoặc trạng thái quan trọng, cần xác định liệu có tương tác bậc cao cần kiểm tra thêm hay không.

Một bộ dữ liệu tốt không nhất thiết là bộ dữ liệu lớn nhất. Nó cần chứng minh được các lớp, biên, nhánh và rủi ro đã chọn có lý do rõ ràng, đồng thời không lặp lại những trường hợp không bổ sung độ bao phủ.

## 12. Sai lầm thường gặp

- **Nhầm test case trừu tượng với tiêu đề chung chung.** Nếu không có tiền điều kiện, biến, ràng buộc và kỳ vọng dạng quy tắc, không thể suy ra trường hợp cụ thể một cách nhất quán.
- **Nhầm test case cụ thể với lần thực thi.** Test case cụ thể mô tả tình huống và dữ liệu; kết quả đạt/không đạt thuộc về lần thực thi trên phiên bản và môi trường cụ thể.
- **Sao chép logic cho từng bộ dữ liệu.** Dễ tạo khác biệt không chủ ý và tăng chi phí bảo trì.
- **Dùng một bộ dữ liệu cho nhiều mục tiêu không liên quan.** Khi thất bại, khó xác định quy tắc nào gây ra lỗi.
- **Không cô lập dữ liệu.** Test case phụ thuộc vào thứ tự chạy hoặc trạng thái còn sót lại từ lần trước.
- **Dùng dữ liệu thực tế không được kiểm soát.** Có thể gây rủi ro riêng tư và khiến kết quả không ổn định.
- **Không ghi môi trường và cấu hình.** Cùng dữ liệu nhưng khác múi giờ, feature flag hoặc phiên bản API có thể cho kết quả khác.
- **Sinh dữ liệu động mà không lưu dấu vết.** Lỗi không thể tái hiện vì không biết chính xác giá trị đã sinh.
- **Gom quá nhiều tổ hợp vào một test case.** Báo cáo khó chẩn đoán và không chỉ ra bộ dữ liệu nào gây lỗi.
- **Coi bao phủ dữ liệu là bao phủ yêu cầu.** Có nhiều bộ dữ liệu không chứng minh rằng mọi quy tắc quan trọng đã được kiểm tra.

## 13. Quy trình thiết kế từ trừu tượng đến cụ thể

1. **Xác định yêu cầu và test condition.** Tách từng quy tắc hoặc hành vi cần kiểm chứng và ghi liên kết nguồn.
2. **Viết test case trừu tượng.** Mô tả mục tiêu, tiền điều kiện, biến, ràng buộc dữ liệu, thao tác và kết quả mong đợi dạng quy tắc.
3. **Chọn mục tiêu bao phủ.** Dùng phân lớp tương đương, giá trị biên, bảng quyết định, mô hình trạng thái hoặc đánh giá rủi ro để xác định các tình huống cần có.
4. **Tạo test case cụ thể.** Thay biến bằng giá trị xác định hoặc tham chiếu fixture; xác định ID, môi trường, bước và kết quả mong đợi cụ thể.
5. **Kiểm tra tính độc lập.** Bảo đảm dữ liệu được chuẩn bị và dọn dẹp phù hợp; mỗi trường hợp có thể chạy lặp lại.
6. **Thiết lập truy vết.** Liên kết requirement, test case trừu tượng, test case cụ thể và lần thực thi.
7. **Rà soát số lượng và rủi ro.** Loại bỏ dữ liệu trùng lặp không tăng bao phủ; bổ sung tổ hợp có rủi ro cao còn thiếu.
8. **Thực thi và lưu bằng chứng.** Ghi phiên bản, môi trường, dữ liệu thực tế, kết quả và lỗi phát hiện.
9. **Cập nhật khi quy tắc thay đổi.** Xem xét test case trừu tượng, tất cả trường hợp cụ thể liên quan và các lần chạy cần thực hiện lại.

### Mẫu test case trừu tượng

| Trường | Nội dung |
|---|---|
| ID | Mã ổn định của logic kiểm thử |
| Requirement / rule | Liên kết tới yêu cầu nguồn |
| Mục tiêu | Hành vi hoặc rủi ro cần kiểm chứng |
| Tiền điều kiện | Trạng thái và quan hệ dữ liệu tổng quát |
| Tham số | Tên biến, kiểu, miền giá trị và ràng buộc |
| Thao tác | Hành động hoặc sự kiện cần thực hiện |
| Kết quả mong đợi | Quy tắc đầu ra, trạng thái và tác động phụ |
| Bao phủ | Lớp, biên, quy tắc, trạng thái hoặc rủi ro |

### Mẫu test case cụ thể

| Trường | Nội dung |
|---|---|
| ID | Mã duy nhất của tình huống cụ thể |
| Abstract test case ID | Liên kết tới logic trừu tượng |
| Môi trường / cấu hình | Phiên bản API, múi giờ, feature flag hoặc cấu hình liên quan |
| Dữ liệu | Giá trị cụ thể hoặc fixture có thể tái tạo |
| Tiền điều kiện | Trạng thái thực tế trước khi chạy |
| Các bước | Trình tự thao tác rõ ràng |
| Kết quả mong đợi | Giá trị, mã phản hồi, trạng thái và tác động phụ cụ thể |
| Bằng chứng | Log, phản hồi, bản ghi, ảnh chụp hoặc ID giao dịch |

## 14. Tự rà soát chất lượng

Trước khi chuyển test case sang chuẩn bị và thực thi, hãy kiểm tra:

- Test case trừu tượng có mô tả rõ mục tiêu, nguồn, biến, ràng buộc và kỳ vọng không?
- Mỗi test case cụ thể có thể được lần ngược về logic trừu tượng và yêu cầu nguồn không?
- Các giá trị cụ thể có đại diện cho đúng lớp, biên hoặc quy tắc đã chọn không?
- Tiền điều kiện và dữ liệu có thể chuẩn bị ổn định, độc lập không?
- Kết quả mong đợi có đủ cụ thể để so sánh với kết quả thực tế không?
- Môi trường, cấu hình và đơn vị có được ghi khi chúng ảnh hưởng đến kết quả không?
- Dữ liệu động có được lưu dấu vết để tái hiện không?
- Mỗi lần thực thi có ID và bằng chứng riêng không?
- Số lượng test case có phản ánh các quy tắc và rủi ro cần bao phủ không?

Tách test case trừu tượng khỏi dữ liệu thực thi cụ thể giúp giữ logic kiểm thử nhất quán, chọn dữ liệu có chủ đích và tái hiện kết quả đáng tin cậy. Khi các liên kết giữa yêu cầu, logic, dữ liệu và lần chạy được duy trì, nhóm có thể mở rộng độ bao phủ mà vẫn kiểm soát được chi phí bảo trì và khả năng truy vết.
