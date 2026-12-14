# Vì sao một khiếm khuyết có thể chưa biểu hiện trong mọi lần chạy

> **Chương: Sai sót và khiếm khuyết** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> Một **defect** có thể hiện diện trong yêu cầu, thiết kế, mã nguồn hoặc cấu hình từ lâu nhưng chỉ tạo ra **failure** khi hệ thống gặp đúng dữ liệu, trạng thái và điều kiện thực thi. Hiểu hiện tượng này giúp người kiểm thử thiết kế test case có giá trị, lựa chọn môi trường và dữ liệu thích hợp, xác định nguyên nhân lỗi khó tái hiện và đánh giá rủi ro còn lại trước khi bàn giao.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **error**, **defect** và **failure** qua một tình huống cụ thể.
2. Giải thích bốn điều kiện từ khi mã chứa defect được thực thi đến khi có thể nhận ra một failure: **đi tới vị trí lỗi, làm sai trạng thái, lan truyền sai lệch và nhận diện kết quả**.
3. Chỉ ra vì sao các yếu tố như dữ liệu biên, trạng thái, cấu hình, thứ tự thao tác, tải hệ thống, thời gian và lịch xen kẽ của các luồng khiến defect xuất hiện không đều.
4. Thiết kế kiểm thử và bằng chứng tái hiện cho lỗi có điều kiện hoặc gián đoạn; phân biệt việc **failure không xảy ra** với việc **failure xảy ra nhưng test không phát hiện**.
5. Đánh giá ý nghĩa thực tế của test pass, code coverage và rủi ro chưa kiểm tra.

## 2. Phân biệt sự tồn tại của defect với sự xuất hiện của failure

Trong kiểm thử phần mềm, ba khái niệm có liên hệ nhưng không đồng nghĩa:

| Thuật ngữ | Bản chất | Ví dụ |
| --- | --- | --- |
| **Error (sai sót)** | Hành động hoặc nhận định sai của con người khi phân tích, thiết kế, lập trình hay kiểm thử. | Lập trình viên hiểu sai điều kiện “chỉ cho phép đăng ký khi còn chỗ”. |
| **Defect / bug / fault (khiếm khuyết)** | Sai lệch có trong một hiện vật phần mềm như đặc tả, mã, cấu hình hoặc dữ liệu. | Điều kiện trong mã dùng toán tử `<=` thay vì `<`. |
| **Failure (hành vi không đáp ứng kỳ vọng)** | Trong một lần thực thi hoặc sử dụng, thành phần/hệ thống cho kết quả khác yêu cầu hoặc không thực hiện chức năng cần thiết. | Hệ thống thông báo đăng ký thành công khi lớp đã đủ người. |

Ví dụ, một hàm sai được triển khai ngày thứ Hai và nằm trong bản chạy ngày thứ Ba. **Defect đã tồn tại cả khi chưa ai gặp tình huống gây lỗi**. Đến thứ Sáu, lớp học vừa đủ số chỗ, người tiếp theo vẫn được chấp nhận; lúc ấy người dùng quan sát thấy **failure**.

Chuỗi quan hệ thường gặp là:

```mermaid
flowchart LR
    A["Sai sót của con người (error)"] --> B["Khiếm khuyết trong hiện vật (defect)"]
    B --> C{"Có điều kiện kích hoạt phù hợp?"}
    C -->|"Chưa"| D["Chưa biểu hiện thành failure ở lần chạy này"]
    C -->|"Có"| E["Trạng thái hoặc hành vi sai"]
    E --> F{"Sai lệch lan tới kết quả quan sát?"}
    F -->|"Không"| G["Sai lệch bị chặn, ghi đè hoặc che khuất"]
    F -->|"Có"| H["Failure ở ranh giới đang xét"]
    H --> I{"Test/giám sát có nhận ra?"}
    I -->|"Có"| J["Ghi nhận failure, điều tra defect"]
    I -->|"Không"| K["Failure chưa được phát hiện"]
```

**Điểm quan trọng:** “Chạy một lần không lỗi” chỉ cho biết **lần chạy ấy** chưa bộc lộ failure trong phạm vi đã quan sát; nó không chứng minh chương trình không có defect. Ngược lại, lỗi báo ra giao diện là failure nhưng nguyên nhân có thể ở mã ứng dụng, cấu hình, dữ liệu, phụ thuộc bên ngoài, thậm chí ở yêu cầu chưa rõ.

## 3. Bốn điều kiện để khiếm khuyết bộc lộ và được phát hiện

Một cách phân tích hữu ích là mô hình **RIPR (Reachability – Infection – Propagation – Revealability)**. Đây là mô hình giải thích điều kiện phát hiện lỗi trong kiểm thử, không phải bốn trạng thái bắt buộc mà phần mềm tự ghi lại.

| Điều kiện | Câu hỏi cần đặt | Ví dụ |
| --- | --- | --- |
| **1. Reachability – Chạm tới vị trí lỗi** | Trong lần chạy đó, có thực sự thực thi phần mã hoặc đường đi chứa defect không? | Người dùng vào chức năng đăng ký lớp, thay vì chỉ xem danh sách lớp. |
| **2. Infection – Phát sinh trạng thái sai** | Khi đi qua vị trí lỗi, nó có khiến kết quả trung gian hoặc trạng thái khác cách hiện thực đúng không? | Lớp đã đủ chỗ nhưng hàm kiểm tra trả về `True`. |
| **3. Propagation – Sai lệch lan truyền** | Trạng thái sai có tiếp tục ảnh hưởng đến đầu ra hoặc hành vi đang kiểm tra, hay bị chặn/ghi đè ở tầng sau? | API dùng kết quả `True` để tạo thêm đăng ký vượt giới hạn. |
| **4. Revealability – Có thể nhận ra sai lệch** | Test có biết **kết quả đúng**, thực hiện đối chiếu và ghi nhận đủ dữ liệu để phát hiện không? | Test kiểm tra cả phản hồi API lẫn số đăng ký đã lưu, thay vì chỉ kiểm tra HTTP 200. |

Ba điều kiện đầu lý giải liệu defect **có gây ra failure ở ranh giới được xét** hay không. Điều kiện cuối giải thích liệu **bộ kiểm thử phát hiện failure đó** hay không. Nếu failure đã xảy ra nhưng không có assertion, log hoặc người quan sát phù hợp, failure vẫn có thật dù báo cáo test ghi “pass”.

### 3.1. Đi tới mã lỗi không đồng nghĩa tạo kết quả sai

Giả sử đoạn mã luôn được gọi khi đăng ký lớp, nhưng defect chỉ làm sai kết quả ở đúng giá trị giới hạn. Hàng nghìn lần gọi với lớp còn nhiều chỗ vẫn trả kết quả đúng. Lần nào cũng **reach** đoạn code, nhưng phần lớn lần chạy **không infection**.

### 3.2. Trạng thái trung gian sai có thể bị che hoặc sửa trước đầu ra

Một dịch vụ có thể tính rằng lớp đã đủ người vẫn được đăng ký. Tuy nhiên, lớp kiểm tra nghiệp vụ thứ hai hoặc cơ sở dữ liệu có thể áp dụng ràng buộc số chỗ, từ chối giao dịch và trả thông báo “đã hết chỗ”. Ở cấp hàm kiểm tra đầu tiên, kết quả đã sai; ở **đầu ra cuối của chức năng đăng ký**, chưa chắc xuất hiện failure dạng “đăng ký vượt chỗ”.

Đừng vì vậy mà coi defect là vô hại: cơ chế chặn có thể bị bỏ qua trong luồng xử lý khác, hoặc hệ thống vẫn tạo ra một failure khác như hiển thị thông báo không đúng hoặc ghi log gây hiểu nhầm.

### 3.3. Không có bằng chứng phát hiện khác với không có failure

Nếu hệ thống tạo hai đăng ký trong khi chỉ còn một chỗ, nhưng test chỉ assert rằng API phản hồi trong 200 ms thì **test có thể pass trong lúc dữ liệu nghiệp vụ đã sai**. Việc thiếu phép kiểm tra có ý nghĩa là vấn đề ở **test oracle** — quy tắc/cơ chế xác định kết quả mong đợi.

Một bộ kiểm thử tốt thường cần kiểm tra:

- **Giá trị trả về:** chấp nhận hay từ chối, mã lỗi và thông điệp.
- **Hậu điều kiện:** số bản ghi, trạng thái chỗ còn lại, tính nhất quán sau giao dịch.
- **Tác động phụ:** sự kiện được phát, email/xác nhận có gửi đúng và không gửi trùng.
- **Ranh giới quan sát:** đang kết luận về một hàm, một API hay cả luồng từ đầu đến cuối?

## 4. Ví dụ xuyên suốt: đăng ký lớp khi số chỗ có giới hạn

Xét một ứng dụng đăng ký khóa học có quy tắc:

> **REQ-REG-01:** Mỗi lớp có sức chứa `capacity`. Chỉ được chấp nhận đăng ký mới khi số đăng ký đã xác nhận `confirmed_seats` **nhỏ hơn** `capacity`. Nếu đã đủ chỗ thì phải từ chối, không được tạo thêm đăng ký xác nhận.

Đoạn Python sau chứa một defect có chủ ý:

```python
# registration.py – phiên bản minh họa CÓ KHIẾM KHUYẾT
def can_register(confirmed_seats: int, capacity: int) -> bool:
    return confirmed_seats <= capacity  # BUG: phải là confirmed_seats < capacity
```

Giả sử `capacity = 30`, ta có:

| `confirmed_seats` | Quy tắc đúng `< 30` | Mã lỗi `<= 30` | Có tạo trạng thái sai? |
| ---: | :---: | :---: | --- |
| 0 | `True` | `True` | Không; lớp còn nhiều chỗ |
| 29 | `True` | `True` | Không; còn một chỗ |
| **30** | **`False`** | **`True`** | **Có; đúng điểm giới hạn** |
| 31 | `False` | `False` | Không có sai khác ở hàm này, dù trạng thái 31 đã vượt sức chứa |

Đây là **defect có điều kiện kích hoạt**: chỉ khi `confirmed_seats == capacity` thì giá trị trả về của hai cách hiện thực khác nhau. Với dữ liệu 0, 10, 20 hoặc 29, defect vẫn tồn tại trong mã nhưng **không biểu hiện thành kết quả sai của hàm**.

### 4.1. Đối chiếu mô hình RIPR cho một lần đăng ký

Giả sử lớp đã có 30/30 chỗ và API gọi hàm `can_register(30, 30)`.

1. **Reachability:** hàm được gọi; nhánh có biểu thức sai được đánh giá.
2. **Infection:** hàm trả `True` nhưng theo REQ-REG-01 phải là `False`.
3. **Propagation:** nếu tầng dịch vụ tin vào `True` và ghi thêm đăng ký, số xác nhận có thể thành 31; nếu bị ràng buộc ở tầng sau chặn và phản hồi chính xác, failure vượt chỗ không xảy ra ở đầu ra cuối.
4. **Revealability:** nếu test đối chiếu kỳ vọng “từ chối + không thêm bản ghi” thì phát hiện; nếu chỉ kiểm tra API không bị sập thì có thể bỏ sót.

So sánh bốn tình huống:

| Tình huống thực thi | Đi tới mã lỗi? | Có trạng thái sai? | Hệ quả quan sát |
| --- | --- | --- | --- |
| Người dùng chỉ xem trang thông tin lớp | Không | Không | Chưa kích hoạt chức năng chứa defect |
| Đăng ký khi lớp có 29/30 chỗ | Có | Không, trong hàm kiểm tra | Có thể xử lý đúng |
| Đăng ký ở 30/30 chỗ, dịch vụ tin vào `True` | Có | Có | Có nguy cơ xác nhận vượt giới hạn |
| Đăng ký ở 30/30 chỗ, tầng sau từ chối đúng và không lưu | Có | Có, ở kết quả trung gian | Defect bị chặn đối với hậu điều kiện “không vượt chỗ” |

**Lưu ý về phạm vi:** Nếu kiểm thử **đơn vị hàm** `can_register`, kết quả `True` ở 30/30 đã là failure của hàm. Nếu kiểm thử **tính đúng của số đăng ký đã lưu**, cần quan sát thêm việc ghi dữ liệu ở tầng sau để kết luận.

### 4.2. Thiết kế test case hướng tới điểm kích hoạt

Đừng chỉ chọn dữ liệu thuận tiện như lớp còn trống. Phân tích giá trị biên cho điều kiện “ít hơn 30”:

| Test ID | `confirmed_seats` | `capacity` | Kết quả đúng | Lý do |
| --- | ---: | ---: | --- | --- |
| TC-REG-01 | 0 | 30 | Cho đăng ký | Giá trị điển hình |
| TC-REG-02 | 29 | 30 | Cho đăng ký | Ngay dưới ngưỡng |
| **TC-REG-03** | **30** | **30** | **Từ chối** | **Đúng ngưỡng, làm lộ `<=`** |
| TC-REG-04 | 31 | 30 | Từ chối | Trạng thái vượt giới hạn, kiểm tra tính phòng vệ |
| TC-REG-05 | 0 | 0 | Từ chối | Lớp có sức chứa bằng 0 nếu hệ thống cho phép trạng thái này |

Khi viết test tự động với `pytest`:

```python
# test_registration.py
import pytest
from registration import can_register


@pytest.mark.parametrize(
    ("confirmed", "capacity", "expected"),
    [
        (0, 30, True),    # TC-REG-01
        (29, 30, True),   # TC-REG-02
        (30, 30, False),  # TC-REG-03: sẽ FAIL với mã lỗi
        (31, 30, False),  # TC-REG-04
        (0, 0, False),    # TC-REG-05
    ],
)
def test_can_register_at_boundaries(confirmed, capacity, expected):
    assert can_register(confirmed, capacity) is expected
```

**Kết quả dự kiến khi thực thi với phiên bản lỗi:** TC-REG-03 và TC-REG-05 sẽ không đạt; các test còn lại đạt. Đây là phân tích dựa trên mã minh họa, không phải báo cáo đã chạy kiểm thử trên hệ thống thật.

Sửa logic thành:

```python
def can_register(confirmed_seats: int, capacity: int) -> bool:
    return confirmed_seats < capacity
```

Đoạn trên chỉ minh họa **quy tắc so sánh**. Trong sản phẩm thật còn cần xác thực đầu vào, kiểm soát quyền đăng ký, giao dịch dữ liệu và xử lý cạnh tranh giữa nhiều yêu cầu.

### 4.3. Vì sao “cả hai nhánh đều được chạy” vẫn có thể bỏ sót?

Xét bộ test chỉ dùng `confirmed_seats = 0` và `31` với `capacity = 30`:

- Lần thứ nhất kiểm tra trường hợp biểu thức trả `True`.
- Lần thứ hai kiểm tra trường hợp biểu thức trả `False`.

Nếu công cụ đo các nhánh của quyết định này, có thể báo rằng cả hai kết quả của điều kiện đã được thực thi. Tuy nhiên **giá trị bằng ngưỡng 30 chưa xuất hiện** và defect `<=` chưa lộ ra. Vì vậy, **branch coverage cao không thay thế được kiểm thử biên** và kiểm tra nội dung kỳ vọng.

## 5. Cùng một đầu vào nhưng trạng thái và bối cảnh khác nhau

Một request có cùng nội dung, ví dụ `POST /registrations` với cùng `class_id` và `student_id`, **không nhất thiết dẫn đến kết quả giống nhau**. Đầu vào thực tế của hệ thống còn bao gồm trạng thái dữ liệu, cấu hình, thời gian và kết quả của các thành phần phụ thuộc.

| Yếu tố thay đổi | Lần chạy chưa bộc lộ defect | Lần chạy có thể bộc lộ defect | Cách kiểm thử phù hợp |
| --- | --- | --- | --- |
| **Dữ liệu nghiệp vụ** | Lớp có 29/30 chỗ | Lớp có đúng 30/30 chỗ | Giá trị biên và các lớp tương đương |
| **Trạng thái trước đó** | Chưa từng xác nhận đăng ký trùng | Tài khoản đã có đăng ký, đang hủy hoặc chờ xử lý | Kiểm thử chuỗi trạng thái |
| **Thứ tự thao tác** | Kiểm tra rồi đăng ký một lần | Hủy, đăng ký lại, refresh liên tiếp | Kiểm thử chuyển trạng thái và hồi quy |
| **Cấu hình / feature flag** | Luồng lỗi không được bật | Bật luồng đăng ký mới trên một nhóm người dùng | Ma trận cấu hình, phân nhóm triển khai |
| **Phiên bản / hạ tầng** | Request vào instance đã sửa | Request vào instance còn lỗi trong giai đoạn rolling deployment | Ghi phiên bản, instance và trace |
| **Thời gian / múi giờ** | Chưa tới hạn đóng đăng ký | Đúng giây chuyển ngày, hết hạn hoặc đổi múi giờ | Cố định đồng hồ, thử sát ranh giới |
| **Phụ thuộc bên ngoài** | Cache mới cập nhật | Cache chứa số chỗ cũ hoặc thông báo bất đồng bộ đến trễ | Kiểm thử tích hợp, kiểm soát độ trễ |
| **Tải và tranh chấp** | Một người đăng ký mỗi lần | Nhiều người đăng ký cùng lúc khi chỉ còn một chỗ | Kiểm thử đồng thời với lịch thực thi có kiểm soát |

Cần phân biệt:

- **Defect xác định nhưng ít gặp:** cùng dữ liệu, trạng thái và môi trường kích hoạt sẽ cho cùng failure. Ví dụ lỗi `<=` ở đúng điểm giới hạn.
- **Defect phụ thuộc lịch thực thi:** failure phụ thuộc thứ tự xử lý bất đồng bộ, luồng hoặc giao dịch; chạy lại cùng request ở mức bên ngoài có thể cho kết quả khác.
- **Bằng chứng đo lường không ổn định:** test có thể báo pass/fail thất thường do thời điểm chờ, dữ liệu còn tồn dư hoặc assertion sai, ngay cả khi logic nghiệp vụ của lần chạy không đổi.

Không nên gọi mọi lỗi “thi thoảng xuất hiện” là **lỗi ngẫu nhiên**. Thường có một hoặc nhiều điều kiện chưa được ghi lại hoặc kiểm soát.

## 6. Ví dụ thứ hai: lỗi cạnh tranh chỉ xảy ra ở một số cách xen kẽ

Giả sử đã sửa toán tử thành `<`, nhưng quy trình xử lý đăng ký vẫn thực hiện theo hai bước riêng biệt:

```text
1. Đọc số chỗ đã xác nhận.
2. Nếu còn chỗ, tạo bản ghi xác nhận mới.
```

Với lớp 29/30 chỗ, hai yêu cầu A và B cùng đến. Một lịch xử lý có vấn đề:

| Thời điểm | Yêu cầu A | Yêu cầu B | Số chỗ đã xác nhận |
| --- | --- | --- | ---: |
| t0 | — | — | 29 |
| t1 | Đọc 29, xác định còn chỗ | — | 29 |
| t2 | — | Đọc 29, xác định còn chỗ | 29 |
| t3 | Tạo đăng ký thành công | — | 30 |
| t4 | — | Tạo đăng ký thành công | **31** |

**Defect ở đây không còn là toán tử `<=`**. Defect là việc **kiểm tra điều kiện và ghi đăng ký không được bảo vệ như một thao tác nguyên tử** hoặc không có cơ chế bảo đảm giới hạn ở tầng lưu trữ. Nếu A hoàn tất trước khi B đọc dữ liệu, B sẽ thấy 30 và bị từ chối: **cùng hai người đăng ký, nhưng thứ tự chạy khác nhau dẫn đến kết quả khác nhau**.

```mermaid
sequenceDiagram
    participant A as Yêu cầu A
    participant D as Dữ liệu lớp
    participant B as Yêu cầu B
    A->>D: Đọc số chỗ: 29
    D-->>A: 29/30
    B->>D: Đọc số chỗ: 29
    D-->>B: 29/30
    A->>D: Tạo đăng ký A
    D-->>A: Thành công (30/30)
    B->>D: Tạo đăng ký B
    D-->>B: Thành công (31/30)
```

Một số điều kiện cần lưu ý:

1. Để biểu hiện “31 đăng ký được xác nhận”, thao tác ghi và cơ chế lưu trữ phải cho phép cả hai bản ghi hoàn tất. Hệ thống có khóa, giao dịch/điều kiện cập nhật nguyên tử hoặc ràng buộc thích hợp có thể chặn lượt thứ hai.
2. Nếu hai luồng đọc 29 rồi cùng **ghi đè** bộ đếm thành 30, hệ thống có thể không hiện con số 31 nhưng lại có **hai bản ghi đăng ký**; đó là một dạng sai lệch nhất quán khác. Test chỉ kiểm tra bộ đếm sẽ bỏ sót.
3. Việc thêm một câu `sleep` cố định vào test không bảo đảm tái hiện ổn định trên mọi máy. Để chẩn đoán, có thể đồng bộ hai luồng tại điểm sau khi đọc dữ liệu, thu trace/correlation ID và xác minh hậu điều kiện giao dịch.

**Hướng phòng ngừa** thường là kiểm tra và cập nhật chỗ trống trong một giao dịch có kiểm soát tranh chấp, dùng thao tác cập nhật có điều kiện, khóa hoặc cơ chế đặt chỗ với ràng buộc nhất quán phù hợp. Lựa chọn cụ thể phụ thuộc cơ sở dữ liệu, yêu cầu thông lượng và cách biểu diễn số chỗ; kiểm thử phải xác minh **hậu điều kiện “không bao giờ xác nhận quá sức chứa”** trên đúng kiến trúc đã chọn.

## 7. Những cách một defect bị che khuất

Ngay cả khi đường đi lỗi đã chạy, người kiểm thử vẫn có thể không thấy failure ở tầng đang quan sát. Các cơ chế thường gặp:

| Cơ chế | Điều xảy ra | Cạm bẫy khi kiểm thử |
| --- | --- | --- |
| **Đường chạy chưa tới lỗi** | Nhánh bị bỏ qua do điều kiện, quyền, feature flag hoặc cache | Chỉ kiểm tra happy path rồi kết luận toàn chức năng đúng |
| **Dữ liệu không làm lộ sai khác** | Mã lỗi và mã đúng cùng trả một kết quả với đầu vào thường gặp | Không kiểm tra giá trị biên, null, danh mục hiếm hoặc dữ liệu bất hợp lệ |
| **Sai lệch bị sửa/ghi đè** | Tầng sau tính lại giá trị đúng, từ chối giao dịch hoặc rollback | Dựa hoàn toàn vào kết quả UI; bỏ qua dấu hiệu sai ở tầng nội bộ |
| **Điều kiện lỗi đã xảy ra nhưng thao tác retry thành công** | Một request đầu lỗi rồi cơ chế retry tự xử lý | Chỉ nhìn phản hồi cuối, bỏ qua log và tác động phụ có thể bị lặp |
| **Quan sát sai thuộc tính** | Test chỉ kiểm tra HTTP status, thời gian phản hồi hoặc “không crash” | Không xác minh dữ liệu được lưu, nghiệp vụ, quyền truy cập, sự kiện |
| **Oracle sai hoặc thiếu** | Test kỳ vọng sai, không có assertion, hoặc assertion quá lỏng | “Pass” dù kết quả trái yêu cầu |
| **Môi trường không đại diện** | Chỉ chạy một instance, dữ liệu nhỏ, không có lệch thời gian hay tải | Không thấy failure của hệ thống triển khai thực tế |
| **Lấy mẫu / ghi log không đầy đủ** | Failure xảy ra nhưng không có trace hoặc số liệu phù hợp | Khó phân biệt chưa xảy ra với chưa được ghi nhận |

**Che khuất không có nghĩa là an toàn.** Một lần retry có thể giúp người dùng nhận kết quả đúng nhưng tạo hai email hoặc trừ tiền hai lần nếu thao tác không idempotent; một cơ chế fallback có thể giấu thông báo lỗi nhưng trả dữ liệu cũ. Khi đánh giá, phải xác định *đúng hậu điều kiện* nào là quan trọng.

### 7.1. Trường hợp test “xanh” nhưng nghiệp vụ sai

Giả sử API chấp nhận thêm người thứ 31 và trả HTTP 200:

```python
# Assertion quá yếu: không phát hiện vi phạm sức chứa
assert response.status_code == 200

# Cần kiểm tra chính sách ở ngữ cảnh thử lớp đã đủ chỗ;
# mã trạng thái và schema phải theo hợp đồng API thực tế.
assert response.json()["accepted"] is False
assert count_confirmed_registrations(class_id) == 30
```

Nếu hợp đồng API quy định trả HTTP 409 khi hết chỗ, test còn cần kiểm tra mã này. Nếu API có quy ước khác, assertion phải theo **hợp đồng đã được thống nhất**, không tự chọn số 409/200 tùy ý.

Ví dụ cho thấy một **failure có thể tồn tại dù test không báo lỗi**. Trước khi quy nguyên nhân cho mã ứng dụng, cần rà soát cả yêu cầu và test oracle.

## 8. Thiết kế kiểm thử để chủ động làm lộ defect

Việc một defect chỉ bộc lộ trong vài lần chạy không có nghĩa phải “thử thật nhiều lần và hy vọng”. Có thể dùng phân tích điều kiện và dữ liệu để đưa hệ thống vào những trạng thái có xác suất kích hoạt cao hơn.

### 8.1. Từ yêu cầu đến tập điều kiện kích hoạt

Với REQ-REG-01, đặt câu hỏi theo các chiều:

| Chiều kiểm thử | Các giá trị/tình huống điển hình | Kỹ thuật phù hợp |
| --- | --- | --- |
| Số chỗ đã đăng ký | 0, `capacity - 1`, `capacity`, `capacity + 1` | Phân vùng tương đương, giá trị biên |
| Sức chứa | 0 nếu hợp lệ, 1, 30, giá trị tối đa được hỗ trợ | Giá trị biên, kiểm tra giới hạn |
| Trạng thái đăng ký | Đang chờ, xác nhận, hủy, hoàn tiền | Chuyển trạng thái, bảng quyết định |
| Quyền và cờ tính năng | Người học hợp lệ/không hợp lệ, cờ bật/tắt | Bảng quyết định, tổ hợp điều kiện |
| Thứ tự hành động | Đăng ký → hủy → đăng ký lại; đăng ký trùng | Test theo chuỗi hành vi |
| Đồng thời | Một người, hai người khi còn một chỗ, nhiều request trùng | Test tranh chấp, stress có kiểm soát |
| Thành phần phụ thuộc | DB khả dụng/chậm, cache mới/cũ, message queue trễ | Integration test, mô phỏng lỗi và retry |

Ví dụ bảng quyết định rút gọn cho phép đăng ký:

| Còn chỗ? | Đã đăng ký trước đó? | Đủ điều kiện tham gia? | Kết quả mong đợi |
| :---: | :---: | :---: | --- |
| Có | Không | Có | Chấp nhận |
| Không | Không | Có | Từ chối vì hết chỗ |
| Có | Có | Có | Không tạo đăng ký xác nhận trùng |
| Có | Không | Không | Từ chối vì không đủ điều kiện |

Một testcase nên gắn với **quy tắc và rủi ro cụ thể**, không đơn thuần với một dòng mã. Nếu có nhiều tổ hợp, có thể dùng thiết kế cặp (pairwise) để giảm số trường hợp, nhưng vẫn phải **bắt buộc bao phủ các điều kiện có rủi ro cao** như đúng ngưỡng và cập nhật đồng thời.

### 8.2. Chọn cấp độ kiểm thử đúng với vị trí có thể bị lỗi

| Cấp độ / hoạt động | Có thể phát hiện điều gì? | Giới hạn cần nhớ |
| --- | --- | --- |
| **Review yêu cầu / review mã (static)** | Cụm “ít hơn” được viết thành toán tử `<=`; thiếu ràng buộc về đồng thời | Không chứng minh hành vi thực tế của toàn hệ thống |
| **Unit test** | Điều kiện ngưỡng sai ở `can_register` | Không thấy ràng buộc giữa API, transaction và DB |
| **Integration test** | Tạo bản ghi trùng, ghi dữ liệu sai, rollback/retry bất thường | Có thể không đại diện mọi luồng giao diện và người dùng |
| **System / end-to-end test** | Người dùng nhận xác nhận nhưng dữ liệu hoặc số chỗ sai | Chạy chậm hơn, chẩn đoán nguyên nhân thường khó hơn |
| **Kiểm thử phi chức năng** | Tranh chấp dưới tải, timeout, retry, phân tán instance | Phải có điều kiện tải và phép đo phù hợp |
| **Acceptance / validation** | Chính sách sức chứa và trải nghiệm từ chối có thực sự phù hợp nhu cầu không? | Không thay thế kiểm tra chi tiết kỹ thuật |

Một chức năng có thể vượt unit test mà vẫn hỏng khi nhiều request cùng đến. Ngược lại, end-to-end test có thể cho biết đăng ký thất bại nhưng chưa chỉ ra lỗi nằm ở phép so sánh hay ở đồng bộ giao dịch. Kết hợp nhiều cấp độ giúp vừa **phát hiện** vừa **khoanh vùng** defect.

### 8.3. Kiểm thử thủ công và tự động

- **Tự động hóa** các biên xác định, bảng quyết định ổn định, hồi quy của defect đã sửa và các hậu điều kiện đo được.
- **Kiểm thử thủ công/khám phá** để tìm trình tự thao tác bất ngờ: refresh nhiều lần, đăng ký rồi hủy, mở hai tab, thay đổi quyền hoặc lớp trong khi đang thao tác.
- **Kiểm thử đồng thời có điều khiển** cho các race condition: bố trí hai request cùng vượt qua mốc đọc dữ liệu, dùng barrier hoặc công cụ thích hợp để tăng khả năng tái hiện và lưu dấu vết.

Việc test có thể tự động chạy 1.000 lần không tự tạo ra giá trị nếu 1.000 lần ấy đều dùng trạng thái 0/30 hoặc không kiểm tra kết quả nghiệp vụ.

## 9. Tái hiện failure không ổn định: thu thập điều kiện, không đoán mò

Khi nhận báo cáo “thỉnh thoảng đăng ký vượt số chỗ”, mục tiêu trước mắt là **biến lần chạy đã phát hiện failure thành một thí nghiệm có thể phân tích**.

### 9.1. Bộ thông tin nên ghi cùng defect

| Nhóm thông tin | Nội dung cần ghi |
| --- | --- |
| **Định danh** | Defect ID, yêu cầu liên quan, người phát hiện, thời điểm (kèm múi giờ) |
| **Phiên bản** | Commit/build, phiên bản ứng dụng, service/instance, feature flag, cấu hình giới hạn |
| **Dữ liệu và trạng thái trước chạy** | Class ID thử nghiệm, capacity, confirmed seats, quyền, trạng thái đăng ký liên quan |
| **Bước thao tác** | Request hoặc thao tác theo thứ tự, khoảng thời gian giữa các bước, số luồng và số request đồng thời |
| **Kết quả mong đợi** | Từ chối ở 30/30, không tạo bản ghi mới |
| **Kết quả thực tế** | Có thêm đăng ký; trạng thái phản hồi; dữ liệu trong DB sau giao dịch |
| **Bằng chứng** | Request/response đã loại bỏ bí mật, correlation ID, trace, log, ảnh chụp, video nếu hữu ích |
| **Tần suất thử nghiệm** | Số lần thấy failure trên số lần thử và điều kiện thử tương ứng |
| **Tác động** | Phạm vi lớp/người dùng bị ảnh hưởng, hệ quả kinh doanh và phương án tạm thời nếu cần |

Không đưa token truy cập, thông tin cá nhân hoặc dữ liệu sản xuất nhạy cảm vào báo cáo công khai. Dùng ID thử nghiệm, dữ liệu được ẩn danh hoặc môi trường cô lập.

### 9.2. Cách điều tra có thứ tự

1. **Xác minh yêu cầu và oracle:** số chỗ thực sự có tính các đăng ký đang chờ không? Quy tắc áp dụng cho trạng thái nào?
2. **Khoanh phạm vi:** lỗi ở unit logic, API, thao tác lưu, cache hay giao diện? Có trường hợp người dùng nhìn thấy lỗi nhưng DB đúng, hoặc ngược lại?
3. **Giữ nguyên bằng chứng:** lưu build, flag, dữ liệu trước/sau, trace và thời điểm thay vì chỉ chụp màn hình kết quả cuối.
4. **Thử biến từng yếu tố:** số chỗ 29/30 so với 30/30; một request so với hai request; cùng instance so với nhiều instance.
5. **Kiểm soát điều kiện khó lặp:** đóng băng đồng hồ trong test, reset dữ liệu, điều phối lịch xen kẽ, dùng random seed nếu có thành phần ngẫu nhiên.
6. **Xác nhận nguyên nhân:** tìm điều kiện tối thiểu tạo failure; thêm test có khả năng thất bại với phiên bản lỗi.
7. **Sửa và kiểm tra:** chạy lại test tái hiện, test hồi quy liên quan, và kiểm chứng trên cấu hình/build dự kiến bàn giao.

Nếu không tái hiện được ngay, **không nên mặc định defect không tồn tại**. Hãy ghi rõ điều kiện đã thử, giới hạn bằng chứng và mức rủi ro còn lại. Đồng thời tránh khẳng định đã tìm được nguyên nhân chỉ vì thấy trùng hợp với tải cao hay cấu hình cụ thể.

### 9.3. Flaky test, failure gián đoạn và hạ tầng test

Một test có thể lúc pass lúc fail vì:

- **Ứng dụng có defect gián đoạn** thực sự, ví dụ tranh chấp giữa hai giao dịch.
- **Test không cô lập trạng thái**, đọc dữ liệu từ lần chạy trước hoặc chờ bằng `sleep` với thời gian không ổn định.
- **Môi trường có vấn đề**, ví dụ mạng test chập chờn, service tạm không sẵn sàng hoặc tài nguyên thiếu.
- **Oracle/điểm quan sát chưa phù hợp**, ví dụ đọc dữ liệu bất đồng bộ quá sớm dù đặc tả cho phép cập nhật sau một khoảng thời gian.

Điều tra phải xác định trường hợp nào bằng log, yêu cầu và cách kiểm soát thí nghiệm. “Chạy lại tới khi pass” chỉ thay đổi trạng thái báo cáo; nó không chứng minh rủi ro đã được xử lý.

## 10. Defect hiếm gặp ảnh hưởng thế nào đến độ bao phủ và quyết định bàn giao?

Giả sử bộ test có 100 trường hợp và 100 trường hợp đều pass, nhưng **không trường hợp nào thử lúc lớp đã đủ chỗ**. Không có cơ sở để kết luận logic ranh giới đúng. Tương tự, test pass một lần dưới tải nhẹ không chứng minh chức năng an toàn trước yêu cầu đồng thời.

Các chỉ số cần đọc đúng ngữ cảnh:

| Chỉ số | Nói lên điều gì | Không chứng minh điều gì |
| --- | --- | --- |
| **Test pass rate** | Tỷ lệ test đạt trong tập và phiên chạy cụ thể | Không chứng minh tình huống chưa đưa vào test là đúng |
| **Statement/branch coverage** | Phần mã hoặc nhánh được thực thi | Không bảo đảm giá trị biên, oracle hoặc hậu điều kiện đã được kiểm tra |
| **Requirement coverage** | Yêu cầu có liên kết với hoạt động kiểm thử | Không chứng minh mọi điều kiện của yêu cầu đều đã được kiểm tra đủ sâu |
| **Risk coverage** | Mức độ các tình huống quan trọng đã được kiểm chứng bằng bằng chứng phù hợp | Không loại bỏ hoàn toàn khả năng có defect chưa biết |
| **Tần suất tái hiện quan sát** | Số lần failure xuất hiện trong các phép thử có điều kiện xác định | Không tự động là xác suất lỗi trong toàn bộ người dùng sản xuất |

### 10.1. Dùng rủi ro để chọn test hiệu quả

Phân tích rủi ro kết hợp **khả năng gặp điều kiện kích hoạt** với **mức tác động nếu failure xảy ra**; đây là đánh giá định tính hoặc định lượng theo dữ liệu dự án, không phải con số được suy ra chỉ từ vài lần thử.

Ví dụ:

| Rủi ro | Khả năng trong ngữ cảnh | Tác động tiềm tàng | Kiểm thử ưu tiên |
| --- | --- | --- | --- |
| Sai toán tử khi đúng sức chứa | Đơn giản để kích hoạt vào giờ lớp đầy | Xác nhận quá số chỗ, phải xử lý thủ công | Test biên ở unit và API |
| Tranh chấp hai request vào chỗ cuối | Có thể gặp lúc đăng ký mở bán | Vượt sức chứa, sai lệch dữ liệu và thông báo | Integration/concurrency test với hậu điều kiện |
| Cache hiển thị chỗ trống cũ | Phụ thuộc cập nhật bất đồng bộ | Người dùng hiểu nhầm còn chỗ | E2E và kiểm tra hợp đồng nhất quán |
| Sai lệch giờ đóng đăng ký | Tập trung ở thời điểm chuyển ngày/hết hạn | Đăng ký ngoài thời gian quy định | Test thời gian/múi giờ và cấu hình |

Nếu failure hiếm nhưng có thể gây mất tiền hoặc sai quyền truy cập, **mức ưu tiên kiểm thử vẫn có thể cao**. Ngược lại, vài lỗi trình bày dễ gặp nhưng ít tác động có thể được xếp sau các điều kiện nghiệp vụ quan trọng.

### 10.2. Khi nào có đủ căn cứ để nói “sẵn sàng bàn giao”?

Nhóm nên lưu bằng chứng cho **đúng build phát hành**, bao gồm:

1. Các điều kiện biên và trạng thái có rủi ro cao đã được thử ở cấp thích hợp.
2. Các defect quan trọng đã được xử lý hoặc có quyết định chấp nhận rủi ro được người có thẩm quyền phê duyệt.
3. Test hồi quy chứng minh sửa defect không phá chức năng liên quan.
4. Dữ liệu, môi trường, cấu hình, phiên bản và giới hạn kiểm thử được ghi rõ.
5. Giám sát sau phát hành có khả năng phát hiện failure có điều kiện nếu chúng vẫn xảy ra.

**Verification** giúp kiểm tra rằng hiện thực tuân theo tiêu chí chấp nhận, kể cả ở các trường hợp biên. **Validation** giúp xác nhận rằng những tiêu chí đó thực sự phục vụ nhu cầu sử dụng. Một bộ test chạy hoàn toàn xanh không thay thế được việc làm rõ chính sách và đánh giá tác động nghiệp vụ.

## 11. Bài tập vận dụng

### Bài tập 1 — Giải thích vì sao cùng một defect có lúc không gây failure

Hàm `can_register` chứa `<=` thay vì `<`. Tester chạy hai đầu vào với sức chứa 30:

- Lượt A: số chỗ đã xác nhận là 29.
- Lượt B: số chỗ đã xác nhận là 30.

**Câu hỏi:** Vì sao lượt A đúng còn lượt B sai, dù cùng chạy một phiên bản mã? Hãy chỉ rõ điều kiện RIPR tạo khác biệt.

**Đáp án tham khảo:** Cả hai đều đi tới biểu thức. Ở 29, `29 <= 30` và `29 < 30` đều đúng nên không có infection. Ở 30, biểu thức sai trả `True` còn quy tắc trả `False` nên có infection. Nếu tầng sau chấp nhận và lưu thêm đăng ký, sai lệch lan thành failure; assertion đúng sẽ phát hiện.

### Bài tập 2 — Test pass nhưng dữ liệu sai

API trả HTTP 200 sau khi chấp nhận hai người vào một chỗ cuối cùng; test chỉ kiểm tra thời gian phản hồi dưới một giây và trạng thái HTTP thuộc nhóm 2xx.

**Câu hỏi:** Test pass có đồng nghĩa không có failure không? Nêu ít nhất hai phép kiểm tra cần bổ sung.

**Đáp án tham khảo:** Không. Failure nghiệp vụ đã xảy ra nếu hai đăng ký đều được xác nhận làm vượt sức chứa. Test cần kiểm tra số đăng ký thực sự được xác nhận **không quá capacity**, và chỉ **một** trong hai yêu cầu cạnh tranh được xác nhận thành công (hoặc theo đúng hợp đồng đăng ký/đặt chỗ của hệ thống). Cũng nên kiểm tra thông điệp trả về và tính nhất quán của dữ liệu sau giao dịch.

### Bài tập 3 — Phân tích lỗi khó tái hiện

Một sản phẩm báo “đăng ký trùng không thường xuyên”. Mười lần thử thủ công không tái hiện; báo cáo đầu tiên xảy ra khi nhiều người cùng thao tác lúc mở lớp.

**Câu hỏi:** Hãy đề xuất tối thiểu bốn thông tin cần ghi và một cách thử có khả năng bộc lộ nguyên nhân.

**Đáp án tham khảo:** Ghi build/instance, số chỗ trước và sau, ID lớp/đăng ký, thứ tự và thời điểm request, số request đồng thời, log/correlation ID, cấu hình và phản hồi. Tạo môi trường thử cô lập, đặt lớp còn một chỗ rồi đồng bộ hai request để cả hai đọc trạng thái trước khi ghi; sau đó kiểm tra số bản ghi và phản hồi. Việc không tái hiện trong 10 lần thử thủ công chỉ mô tả giới hạn của phép thử đó.

### Bài tập 4 — Đọc chỉ số chất lượng

Một nhóm cho biết “branch coverage 100% và 100% test pass”, nhưng không có test với `confirmed_seats == capacity`.

**Câu hỏi:** Còn rủi ro nào và nên bổ sung gì?

**Đáp án tham khảo:** Bộ test có thể đã đi qua cả hai kết quả `True/False` mà vẫn chưa kiểm tra điểm bằng ngưỡng, nơi `<=` khác `<`. Bổ sung test biên đúng giới hạn và hậu điều kiện không tạo thêm đăng ký; nếu xử lý đồng thời, bổ sung test tranh chấp ở chỗ cuối.

## 12. Checklist ngắn khi gặp lỗi “thi thoảng mới xuất hiện”

- [ ] Xác định **hành vi mong đợi** từ yêu cầu và **failure thực tế** ở ranh giới nào.
- [ ] Tìm dữ liệu/đường chạy giúp **reach** vị trí nghi có defect.
- [ ] So sánh trạng thái trung gian để biết **infection** có xảy ra không.
- [ ] Theo dõi sai lệch qua các tầng để tìm nơi **propagation** bị chặn hoặc lan rộng.
- [ ] Kiểm tra oracle, assertion và log để bảo đảm có thể **reveal** failure.
- [ ] Ghi trạng thái trước chạy, build, cấu hình, thời gian, thứ tự và số luồng.
- [ ] Bổ sung test biên, test trạng thái, integration hoặc concurrency theo rủi ro.
- [ ] Chạy lại đúng test tái hiện và hồi quy sau sửa; lưu bằng chứng gắn với phiên bản.
- [ ] Đánh giá phần rủi ro còn lại khi quyết định bàn giao.

---

## Ghi nhớ

Một **defect tồn tại trong hiện vật** không có nghĩa **mọi lần chạy đều sinh failure**: lần chạy có thể chưa tới mã lỗi, chưa gặp dữ liệu gây sai trạng thái, sai lệch bị chặn trước đầu ra, hoặc failure xảy ra nhưng không được kiểm thử nhận diện. Để tăng khả năng phát hiện, hãy xuất phát từ **yêu cầu và rủi ro**, chủ động tạo **điều kiện kích hoạt**, kiểm tra **hậu điều kiện và tác động phụ**, đồng thời lưu đủ **môi trường và bằng chứng thực thi**. Số lượng test chạy hoặc tỷ lệ pass chỉ có ý nghĩa khi biết rõ **điều gì đã được thử và điều gì vẫn có thể bị bỏ sót**.
