# Đầu vào, đầu ra và kiểm tra dữ liệu ở ranh giới chương trình

Một chương trình có thể thực hiện phép tính hoàn toàn đúng nhưng vẫn tạo ra kết quả sai, làm mất dữ liệu hoặc gây rủi ro bảo mật nếu nó **hiểu nhầm đầu vào**. Ví dụ, một dịch vụ học trực tuyến nhận JSON chứa mã bài học và câu trả lời. Nếu người gửi cung cấp mã bài học rỗng, một chuỗi quá dài, JSON sai cú pháp hoặc cố tình chèn thêm trường `learner_id`, hệ thống nên làm gì? Tương tự, khi trả kết quả, làm sao bảo đảm ứng dụng bên ngoài hiểu đúng trạng thái, không nhận nhầm thông tin nhạy cảm và không bị lỗi do cách mã hóa?

Trọng tâm của bài này là **ranh giới chương trình** (*program boundary*): nơi dữ liệu đi từ môi trường bên ngoài vào phần logic đáng tin cậy của hệ thống, hoặc từ hệ thống ra tệp, màn hình, mạng, cơ sở dữ liệu hay một chương trình khác. Tại những ranh giới đó, cần **định nghĩa hợp đồng, kiểm tra dữ liệu, chuyển đổi có kiểm soát và xuất kết quả đúng định dạng**.

Bài thuộc chương **Nền tảng lập trình** của module **COMPUTER_SCIENCE_FUNDAMENTALS**. Các kỹ thuật ở đây kết nối biểu diễn thông tin, logic điều kiện, thuật toán, kiểu dữ liệu và độ phức tạp với những tình huống thực tế về hệ điều hành, mạng và cơ sở dữ liệu.

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Nhận diện **đầu vào, đầu ra** và **ranh giới tin cậy** của hàm, chương trình dòng lệnh, tệp, API và dịch vụ.
2. Phân biệt đọc byte, giải mã ký tự, phân tích cú pháp, kiểm tra kiểu, kiểm tra quy tắc nghiệp vụ và phân quyền.
3. Thiết kế **hợp đồng đầu vào/đầu ra** rõ ràng: trường bắt buộc, kiểu, miền giá trị, giới hạn kích thước, trạng thái lỗi.
4. Giải thích vì sao **JSON đúng cú pháp không đồng nghĩa dữ liệu hợp lệ**, và vì sao dữ liệu hợp lệ không đồng nghĩa người dùng có quyền thực hiện hành động.
5. Xử lý trường thiếu, `null`, chuỗi rỗng, số không hợp lệ, ký tự Unicode, thời gian và dữ liệu quá lớn.
6. Viết mã Python dùng thư viện chuẩn để nhận và kiểm tra một yêu cầu nộp bài trước khi chuyển vào logic ứng dụng.
7. Xuất phản hồi có cấu trúc, tránh lộ dữ liệu và phân biệt lỗi của người gửi với lỗi phía máy chủ.
8. Kiểm thử các tình huống biên và kết nối kiểm tra dữ liệu với an toàn SQL, HTML, tệp, mạng và hiệu năng.

## 1. Đầu vào và đầu ra: không chỉ là `input()` và `print()`

**Đầu vào** (*input*) là thông tin mà chương trình sử dụng để quyết định tính toán hoặc thay đổi trạng thái. **Đầu ra** (*output*) là thông tin hoặc tác động mà chương trình tạo ra để bên khác quan sát.

| Ranh giới | Ví dụ đầu vào | Ví dụ đầu ra |
| --- | --- | --- |
| Hàm | Tham số `calculate_total(items)` | Giá trị trả về hoặc ngoại lệ |
| Giao diện dòng lệnh (CLI) | Tham số `--limit 50`, stdin | stdout, stderr, mã thoát |
| Tệp | Dòng CSV, byte JSON, ảnh | Tệp báo cáo, bản ghi log |
| API HTTP | Đường dẫn, header, query, JSON body | Mã trạng thái, header, response body |
| Cơ sở dữ liệu | Hàng kết quả, thông báo lỗi truy vấn | INSERT/UPDATE, giao dịch, bản ghi mới |
| Hàng đợi sự kiện | Thông điệp cùng metadata | Sự kiện khác, xác nhận xử lý |
| Hệ điều hành | Biến môi trường, thời gian, quyền truy cập | Tệp được tạo, tiến trình con, mã lỗi |

Không nên đồng nhất đầu ra với **chuỗi in ra màn hình**. Một API có thể tạo ra dữ liệu JSON và mã trạng thái; một hàm có thể trả đối tượng; một tiến trình có thể thay đổi dữ liệu đã lưu mà không in gì.

### 1.1. Một hàm cũng có hợp đồng đầu vào và đầu ra

~~~python
def percentage(correct: int, total: int) -> float:
    if type(correct) is not int or type(total) is not int:
        raise TypeError("correct và total phải là số nguyên")
    if total <= 0:
        raise ValueError("total phải lớn hơn 0")
    if not 0 <= correct <= total:
        raise ValueError("correct phải nằm trong [0, total]")
    return 100.0 * correct / total


assert percentage(8, 10) == 80.0
~~~

Hợp đồng của hàm nêu **tiền điều kiện** (`total > 0`, `0 <= correct <= total`) và **hậu điều kiện** (trả tỷ lệ từ 0 đến 100). Việc kiểm tra kiểu dùng `type(x) is int` để không vô tình nhận `True` và `False` như số nguyên vì trong Python, `bool` là lớp con của `int`.

Nếu hàm chỉ gọi nội bộ và kiểu được đảm bảo từ những lớp trước, có thể dùng **hợp đồng và kiểm thử** thay vì lặp mọi bước parse ở từng hàm. Nhưng tại ranh giới với bên ngoài, không nên tin rằng khai báo kiểu Python tự xác thực giá trị đang nhận.

## 2. Ranh giới chương trình và ranh giới tin cậy

Một **ranh giới tin cậy** (*trust boundary*) là nơi dữ liệu đi từ một miền có giả định bảo đảm khác sang miền sử dụng dữ liệu để ra quyết định.

Ví dụ:

~~~mermaid
flowchart LR
    A["Trình duyệt / ứng dụng di động"] --> B["HTTP: byte, header"]
    B --> C["Giải mã, parse, validate"]
    C --> D["Xác thực và phân quyền"]
    D --> E["Logic nộp bài"]
    E --> F["Kho dữ liệu"]
    E --> G["Mã hóa phản hồi JSON"]
    G --> A
~~~

Ở ranh giới mạng, client có thể gửi:

- JSON sai cú pháp hoặc sai kiểu.
- Chuỗi vượt giới hạn hoặc chứa ký tự điều khiển.
- Định danh của **người khác**.
- Bản ghi được gửi lại nhiều lần.
- Giá trị được cấu tạo để khai thác lỗi phân tích cú pháp hay lỗi truy vấn.

**Nguyên tắc:** không xem dữ liệu bên ngoài là hợp lệ chỉ vì nó “thường được gửi bởi ứng dụng chính thức”. API có thể bị gọi bởi trình duyệt đã sửa, client cũ, dịch vụ lỗi hoặc chương trình tự viết.

### 2.1. Dữ liệu trong cơ sở dữ liệu có luôn đáng tin?

Không hoàn toàn. Một hàng trong DB có thể đến từ phiên bản phần mềm cũ, quá trình import, thao tác quản trị hoặc lỗi đồng bộ. Khi đọc hàng đó vào một chương trình mới, nó cũng đi qua một **ranh giới biểu diễn và hợp đồng dữ liệu**.

Có thể dựa vào những ràng buộc mạnh đã được DB bảo đảm (ví dụ khóa chính, `NOT NULL`, `CHECK`), nhưng vẫn phải xét điều kiện nghiệp vụ mà DB không thể kiểm tra hoặc chưa được cấu hình.

## 3. Một ví dụ xuyên suốt: API nộp câu trả lời

Một nền tảng học tập có API tiếp nhận câu trả lời dạng văn bản. Client gửi:

~~~json
{
  "lesson_id": "logic-and-reasoning-007",
  "answer": "Em sẽ kiểm tra các giả thiết trước khi kết luận.",
  "attempt_key": "client-req-001"
}
~~~

Trong ví dụ này, hợp đồng quy định:

| Trường | Bắt buộc? | Kiểu | Ràng buộc |
| --- | :---: | --- | --- |
| `lesson_id` | Có | Chuỗi | Chữ thường a–z, số, dấu nối; không rỗng |
| `answer` | Có | Chuỗi Unicode | Có nội dung, tối đa 2.000 điểm mã Unicode; không chứa NUL |
| `attempt_key` | Không | Chuỗi | Nếu có: 8–64 ký tự ASCII thuộc chữ, số, `_`, `-` |

Ngoài ra:

- Body là **một đối tượng JSON**, không phải array hoặc chuỗi đơn.
- HTTP Content-Type là `application/json` với cách mã hóa **UTF-8** theo hợp đồng.
- Payload tối đa **8 KiB = 8.192 byte** trong ví dụ.
- Trường không được khai báo bị **từ chối**; đây là lựa chọn nghiêm ngặt của API minh họa.
- `learner_id` lấy từ **ngữ cảnh đã xác thực ở máy chủ**, không nhận từ client để tránh giả mạo danh tính.
- `created_at` và `submission_id` được tạo ở phía máy chủ.
- `attempt_key` chỉ là khóa do client cung cấp phục vụ chiến lược chống gửi lặp; **bản thân việc kiểm tra hình thức chưa tạo ra bảo đảm idempotency**.

Một phản hồi thành công **sau khi lưu được bản ghi** có thể là:

~~~json
{
  "status": "accepted",
  "submission_id": "sub-001",
  "received_at": "2026-11-29T08:30:00Z"
}
~~~

Phản hồi không cần gửi lại toàn bộ câu trả lời hoặc thông tin định danh học viên. Nếu hệ thống chưa lưu được bản ghi, **không được gửi `accepted` như thể lưu thành công**.

### 3.1. Vì sao cần đặc tả trước khi viết parser?

Nếu không có hợp đồng rõ ràng, các câu hỏi sau có thể gây lỗi:

- `answer: null` có hợp lệ không?
- Chuỗi `"   "` có được coi là câu trả lời?
- `lesson_id` phân biệt chữ hoa và chữ thường không?
- Giới hạn 2.000 được đo bằng **byte UTF-8** hay bằng **ký tự/điểm mã**?
- Có nhận trường ngoài hợp đồng để tương thích phiên bản tương lai không?
- Khi client gửi lại cùng `attempt_key`, có tạo bản ghi mới không?

Mỗi câu hỏi là một **quyết định thiết kế**, không có đáp án phổ quát. Trong bài, ta công bố quy tắc trước rồi thực hiện kiểm tra cho nhất quán.

## 4. Chuỗi xử lý từ byte tới đối tượng hợp lệ

Nhận JSON qua mạng không phải chỉ cần gọi `json.loads`. Một pipeline hoàn chỉnh thường gồm:

~~~mermaid
flowchart TD
    A["Byte + metadata từ ngoài"] --> B{"Giới hạn byte, loại nội dung"}
    B -- "Sai" --> X["Lỗi có mã rõ ràng"]
    B -- "Đúng" --> C["Giải mã UTF-8"]
    C --> D["Phân tích cú pháp JSON"]
    D --> E["Kiểm tra kiểu và schema"]
    E --> F["Kiểm tra miền giá trị"]
    F --> G["Xác thực danh tính & phân quyền"]
    G --> H["Chuyển thành đối tượng nội bộ hợp lệ"]
    H --> I["Xử lý nghiệp vụ / lưu dữ liệu"]
    I --> J["Tạo phản hồi theo hợp đồng"]
    J --> K["Tuần tự hóa + mã hóa byte"]
~~~

Thứ tự cụ thể có thể thay đổi: ví dụ máy chủ có thể kiểm tra xác thực **trước** khi đọc toàn bộ body để tiết kiệm tài nguyên. Sơ đồ chỉ chỉ ra các **loại trách nhiệm**; các bước không đồng nghĩa nhau.

### 4.1. Byte, ký tự và giá trị dữ liệu khác nhau

~~~python
text = "Học"
encoded = text.encode("utf-8")
decoded = encoded.decode("utf-8")

assert decoded == text
assert isinstance(encoded, bytes)
assert len(encoded) != len(text)
~~~

Trong Python, `len(text)` đếm **điểm mã Unicode**, còn `len(encoded)` đếm **byte UTF-8**. Nhiều ký tự tiếng Việt cần nhiều byte.

Nếu giới hạn payload theo băng thông hoặc RAM, cần giới hạn **byte**. Nếu giới hạn câu trả lời theo quy tắc nội dung, có thể dùng **điểm mã** hoặc **cụm ký tự hiển thị**, nhưng phải ghi rõ loại giới hạn.

### 4.2. Parse thành công chưa đủ

Cả hai đoạn JSON sau đều **đúng cú pháp**:

~~~json
{"lesson_id": "logic-and-reasoning-007", "answer": "Một câu trả lời"}
~~~

~~~json
{"lesson_id": 27, "answer": null}
~~~

Đoạn đầu phù hợp cấu trúc cần thiết, đoạn sau **không phù hợp kiểu**. Parser không nhất thiết biết quy tắc tên bài học hoặc việc câu trả lời có thể rỗng.

## 5. Các lớp kiểm tra dữ liệu cần phân biệt

Một yêu cầu đi qua nhiều lớp kiểm tra:

| Lớp | Câu hỏi | Ví dụ bị từ chối |
| --- | --- | --- |
| **Transport** | Loại nội dung, giới hạn byte, encoding đúng không? | Body quá 8 KiB, UTF-8 không hợp lệ |
| **Syntax** | Có giải được định dạng không? | JSON thiếu dấu ngoặc |
| **Structure/schema** | Có trường bắt buộc, kiểu và cấu trúc đúng không? | `answer` là array |
| **Domain/range** | Giá trị có nằm trong miền được chấp nhận không? | `lesson_id` chứa dấu cách |
| **Cross-field semantics** | Các trường có nhất quán với nhau không? | Ngày kết thúc trước ngày bắt đầu |
| **Authentication** | Ai đang gọi? | Không có phiên đăng nhập hợp lệ |
| **Authorization** | Người đó được phép làm việc này không? | Đăng nhập đúng nhưng không được nộp bài này |
| **Business state** | Trạng thái hiện tại có cho phép không? | Bài đã khóa nhận câu trả lời |

**Validation** không thay thế **authentication** và **authorization**. Mã bài học có định dạng hợp lệ nhưng có thể không tồn tại; mã tồn tại nhưng người học có thể không được truy cập.

### 5.1. “Dữ liệu đúng” theo nhiều nghĩa

Lấy `lesson_id = "logic-and-reasoning-007"`:

1. Đúng kiểu **string**.
2. Đúng mẫu ký tự định danh.
3. Tồn tại trong danh mục bài học.
4. Được phép truy cập với học viên đã xác thực.
5. Bài đang mở nhận câu trả lời.

Một regex chỉ kiểm tra được **bước 2**. Những bước còn lại cần dữ liệu nghiệp vụ và quyết định của hệ thống.

### 5.2. Nơi kiểm tra phù hợp

- **Ranh giới nhận dữ liệu**: parse, xác thực cấu trúc, kích thước và miền giá trị cơ bản.
- **Lớp nghiệp vụ**: quyền, trạng thái, quy tắc liên quan nhiều thực thể.
- **Tầng lưu trữ**: ràng buộc không null, khóa duy nhất, khóa ngoại, giao dịch.
- **Ranh giới trả dữ liệu**: chỉ xuất trường được phép, đúng kiểu và đúng định dạng.

Các lớp có thể kiểm tra một số **bất biến trùng nhau** vì mục tiêu khác nhau. Ví dụ API kiểm tra tên đăng nhập còn DB có ràng buộc duy nhất để ngăn cạnh tranh đồng thời.

## 6. Trường thiếu, `null`, rỗng và sai kiểu

Xét bốn yêu cầu:

~~~json
{"lesson_id": "logic-and-reasoning-007"}
~~~

~~~json
{"lesson_id": "logic-and-reasoning-007", "answer": null}
~~~

~~~json
{"lesson_id": "logic-and-reasoning-007", "answer": ""}
~~~

~~~json
{"lesson_id": "logic-and-reasoning-007", "answer": "  "}
~~~

Chúng **không giống nhau**:

- **Thiếu trường**: producer không cung cấp `answer`.
- **`null`**: trường xuất hiện với giá trị null của JSON.
- **Chuỗi rỗng**: có kiểu string nhưng không chứa điểm mã.
- **Chỉ có khoảng trắng**: có ký tự, song không có nội dung nếu quy tắc yêu cầu câu trả lời có chữ.

Theo hợp đồng ví dụ, **cả bốn đều bị từ chối**, nhưng mã lỗi có thể khác theo chính sách API. Việc phân biệt giúp client sửa đúng vấn đề.

### 6.1. Tại sao không nên chỉ viết `if not value`?

~~~python
value = 0
assert not value  # True, nhưng số 0 có thể là một giá trị hợp lệ.

value = False
assert not value  # True, nhưng False có thể là Boolean hợp lệ.
~~~

Đối với một trường điểm từ 0 đến 100, `0` là giá trị hợp lệ. Kiểm tra `if not score` sẽ nhầm **điểm 0** với **thiếu dữ liệu**.

Với kiểu dữ liệu có giá trị 0 hoặc False hợp lệ, hãy kiểm tra **sự hiện diện** và **kiểu** một cách tường minh:

~~~python
payload = {"score": 0}

if "score" not in payload:
    raise ValueError("Thiếu score")

score = payload["score"]
if type(score) is not int or not 0 <= score <= 100:
    raise ValueError("score phải là số nguyên trong [0, 100]")
~~~

## 7. Kiểm tra chuỗi: độ dài, ký tự, Unicode và chuẩn hóa

Chuỗi là loại đầu vào thường gặp nhưng khó xử lý hơn vẻ ngoài.

### 7.1. Định danh và nội dung tự do cần quy tắc khác nhau

**Định danh** như `lesson_id` có thể dùng mẫu chặt:

~~~python
import re

LESSON_ID_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")

assert LESSON_ID_RE.fullmatch("logic-and-reasoning-007")
assert not LESSON_ID_RE.fullmatch("../secret")
assert not LESSON_ID_RE.fullmatch("A B")
~~~

Với **nội dung câu trả lời**, không nên dùng mẫu “chỉ chữ và số”: học viên có thể cần dấu câu, tiếng Việt, xuống dòng, công thức hoặc mã nguồn. Thay vào đó nên kiểm tra:

- Kiểu string.
- Không chỉ toàn khoảng trắng nếu bài yêu cầu có nội dung.
- Giới hạn độ dài theo chính sách đã công bố.
- Không chứa ký tự điều khiển nguy hiểm trong ngữ cảnh lưu/truyền, ví dụ NUL.
- Mã hóa Unicode hợp lệ tại điểm ra byte.

### 7.2. `strip()` để kiểm tra không đồng nghĩa phải sửa dữ liệu

~~~python
answer = "   def f():\n       return 1\n"
if not answer.strip():
    raise ValueError("Câu trả lời không được chỉ chứa khoảng trắng")

# Giữ nguyên answer; không tự xóa thụt lề mã nguồn.
~~~

`strip()` rất hữu ích khi **kiểm tra** chuỗi không rỗng sau khi bỏ khoảng trắng. Nhưng tự động thay `answer` bằng `answer.strip()` có thể thay đổi nghĩa của mã nguồn, định dạng văn bản hoặc chữ ký. Quy tắc chuẩn hóa phải phù hợp loại dữ liệu.

### 7.3. Unicode normalization có thể quan trọng

Hai chuỗi tiếng Việt hiển thị tương tự có thể dùng các chuỗi điểm mã khác nhau (ký tự dựng sẵn hoặc ký tự kết hợp). Nếu hệ thống dùng chuỗi làm **khóa**, cần chính sách nhất quán về Unicode normalization như NFC.

Tuy nhiên, **không được tự động chuẩn hóa mọi loại văn bản**. Với dữ liệu cần giữ nguyên byte hoặc văn bản có chữ ký số, thay đổi mã hóa/normalization có thể làm thay đổi dữ liệu gốc.

**Quy tắc thực hành:** chuẩn hóa **có mục đích**, áp dụng trước kiểm tra phụ thuộc chuẩn hóa, ghi rõ ảnh hưởng tới tính duy nhất và tránh thực hiện nhiều cách chuẩn hóa khác nhau ở các lớp.

## 8. Kiểm tra số: Boolean, số nguyên lớn, số thực và đơn vị đo

### 8.1. Bẫy `bool` trong Python

~~~python
isinstance(True, int)  # True
type(True) is int      # False
~~~

Với trường JSON được yêu cầu là **integer**, nên kiểm tra `type(x) is int` khi không muốn nhận `True` hoặc `False`. Dữ liệu JSON `true` được `json.loads` đổi thành `True`.

### 8.2. `NaN`, vô cực và JSON

JSON chuẩn **không có** `NaN`, `Infinity` hay `-Infinity`. Một số parser có chế độ mở rộng cho phép chúng; Python `json.loads` mặc định có thể chấp nhận những hằng đó. Với giao thức nghiêm ngặt, phải cấu hình **từ chối**.

Ngay cả chuỗi JSON hợp lệ có số mũ cực lớn như `1e999` cũng có thể được chuyển thành số thực vô cực bởi một triển khai cụ thể; nếu ứng dụng nhận số thực, cần kiểm tra `math.isfinite`, miền giá trị và độ chính xác.

### 8.3. Số tiền không nên tùy ý dùng float

~~~python
from decimal import Decimal

unit_price = Decimal("19.90")
quantity = 3
total = unit_price * quantity
assert total == Decimal("59.70")
~~~

Với tiền, thường dùng **số nguyên theo đơn vị nhỏ nhất** hoặc `Decimal` cùng quy tắc làm tròn rõ ràng. Không nên dựa vào `float` cho yêu cầu tính tiền chính xác. Quy tắc còn phải nêu đơn vị: `amount_minor = 100` là 100 VND, 100 xu hay đơn vị khác?

### 8.4. Tràn số và giới hạn runtime

Python cho phép số nguyên lớn theo bộ nhớ, nhưng nhiều ngôn ngữ và hệ quản trị dùng số nguyên 32/64-bit có giới hạn. Khi dữ liệu vượt qua ranh giới dịch vụ, phải xác định **miền giá trị chung** và từ chối/chuyển đổi có kiểm soát trước khi xảy ra tràn hoặc mất độ chính xác.

## 9. Ngày giờ, múi giờ và tính hợp lệ

Một chuỗi như `2026-11-29T08:30:00Z` có múi giờ UTC rõ ràng. Trong khi đó `2026-11-29T08:30:00` không cho biết múi giờ; hai hệ thống có thể hiểu thành hai thời điểm khác nhau.

Khi nhận thời gian, cần xác định:

1. Định dạng: ví dụ RFC 3339 với offset.
2. Đơn vị nếu dùng epoch: **giây** hay **mili giây**?
3. Thời điểm nào: lúc tạo, lúc nhận, lúc bắt đầu hay lúc hoàn tất?
4. Có cho phép thời gian trong tương lai hoặc quá khứ rất xa không?
5. Có cần chống việc client giả mạo thời gian không?

Trong API nộp bài, `received_at` nên do **máy chủ** tạo. Không lấy thời gian do client gửi làm bằng chứng tuyệt đối về hạn nộp.

~~~python
from datetime import datetime, timezone

received_at = datetime.now(timezone.utc)
as_text = received_at.isoformat().replace("+00:00", "Z")
~~~

Mã này tạo thời gian UTC cho phản hồi. Trong hệ thống thật, đồng hồ máy chủ cũng có thể lệch; đối với quy trình yêu cầu tính nhất quán cao cần chính sách thời gian và nguồn có thẩm quyền phù hợp.

## 10. Lỗi đầu vào phải có phản hồi có thể xử lý

Một API không nên trả “Something went wrong” cho mọi vấn đề, nhưng cũng không nên trả cho client thông tin nội bộ như stack trace, mật khẩu, câu SQL hay vị trí tệp hệ thống.

### 10.1. Ví dụ hợp đồng lỗi JSON

~~~json
{
  "error": {
    "code": "INVALID_ANSWER",
    "message": "answer phải là chuỗi có nội dung, tối đa 2000 điểm mã"
  }
}
~~~

**`code`** là mã ổn định để phần mềm xử lý; **`message`** là mô tả dễ hiểu cho người dùng hoặc người tích hợp. Nên giữ thông điệp cụ thể vừa đủ để sửa lỗi mà không lộ chi tiết nhạy cảm.

### 10.2. Những mã trạng thái HTTP thường gặp

| HTTP | Tình huống ví dụ | Cách hiểu |
| ---: | --- | --- |
| **201 Created** | Bản ghi nộp bài đã được tạo | Thành công tạo tài nguyên |
| **400 Bad Request** | JSON sai cú pháp hoặc byte không hợp lệ | Không parse được yêu cầu |
| **401 Unauthorized** | Chưa xác thực hợp lệ | Cần cơ chế xác thực phù hợp |
| **403 Forbidden** | Đã xác thực nhưng không có quyền | Không được thực hiện hành động |
| **404 Not Found** | Bài học không tồn tại, hoặc ẩn để tránh lộ tồn tại | Không tìm thấy tài nguyên theo chính sách |
| **409 Conflict** | Mã định danh đã dùng hoặc trạng thái xung đột | Xung đột với trạng thái hiện tại |
| **413 Content Too Large** | Payload vượt giới hạn | Không nhận payload quá lớn |
| **415 Unsupported Media Type** | Body không dùng loại nội dung cho phép | Cần gửi Content-Type hợp lệ |
| **422 Unprocessable Content** | Đúng định dạng nhưng sai kiểu/miền giá trị | Hợp đồng dữ liệu không được đáp ứng |
| **429 Too Many Requests** | Vượt giới hạn tốc độ | Cần giảm tần suất theo chính sách |
| **503 Service Unavailable** | Kho lưu trữ hoặc phụ thuộc thiết yếu tạm lỗi | Không thể hoàn thành ở thời điểm này |

Đây là **một cách ánh xạ hợp lý**; hệ thống có thể chọn mã khác cho một vài trường hợp theo hợp đồng công khai. Điều quan trọng là **nhất quán** và phân biệt lỗi client với lỗi máy chủ.

### 10.3. Không xác nhận thành công trước khi hoàn tất tác động

Nếu API phải ghi vào cơ sở dữ liệu, chỉ trả `201 Created` khi thao tác ghi cần thiết đã thành công theo hợp đồng. Nếu ghi lỗi, không nên trả `accepted` rồi để client tin rằng bài đã được lưu.

Trường hợp dùng **xử lý bất đồng bộ** có thể trả `202 Accepted`, nhưng khi đó hợp đồng phải nói rõ yêu cầu đã vào hàng chờ, chưa chắc xử lý xong, và cách theo dõi trạng thái.

## 11. Python: mô hình dữ liệu đầu vào sau khi kiểm tra

Ta dùng một đối tượng **bất biến** để biểu diễn dữ liệu đã vượt qua các kiểm tra cấu trúc cơ bản:

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class SubmitCommand:
    lesson_id: str
    answer: str
    attempt_key: str | None
~~~

`SubmitCommand` là kiểu **nội bộ**; việc khai báo `str` trong type hint **không tự xác thực** JSON ngoài mạng. Hàm nhận dữ liệu phải xây đối tượng này **sau khi** kiểm tra.

### 11.1. Phân biệt dữ liệu chưa tin và đã kiểm tra

~~~text
raw bytes chưa tin
    ↓ giới hạn kích thước / giải mã / parse
dict từ JSON, chưa tin
    ↓ kiểm tra kiểu / trường / miền giá trị
SubmitCommand hợp lệ về cấu trúc
    ↓ xác thực, phân quyền, tra bài học, kiểm tra trạng thái
yêu cầu hợp lệ về nghiệp vụ
    ↓ giao dịch/ghi dữ liệu
phản hồi thành công hoặc lỗi có cấu trúc
~~~

Ý tưởng này giúp tránh tình trạng mọi hàm đều nhận một `dict[str, Any]` rồi đoán dữ liệu có những trường nào. Lớp bên trong có thể làm việc với **kiểu dữ liệu rõ ràng** và bất biến đã được bảo đảm.

**Tuy nhiên:** một đối tượng có kiểu đúng vẫn chưa bảo đảm **tài nguyên tồn tại** hoặc **người học có quyền truy cập**. Những quy tắc đó cần kiểm tra ở lớp nghiệp vụ.

## 12. Python hoàn chỉnh: nhận JSON, kiểm tra và tạo kết quả

Ví dụ dưới đây sử dụng **thư viện chuẩn Python 3.10+**, không cần framework web. Nó minh họa ranh giới HTTP bằng một hàm nhận body bytes, Content-Type, định danh người học đã xác thực và callback lưu bản ghi. Chương trình có thể được chuyển sang framework thật sau khi xác định hợp đồng.

**Giả định của ví dụ:**

- Bộ phận xác thực phía ngoài đã kiểm tra danh tính; tham số `authenticated_learner_id` là kết quả tin cậy của bộ phận ấy, **không** lấy trực tiếp từ JSON do client gửi.
- Callback `save_record` báo thành công **chỉ khi** việc lưu cần thiết hoàn tất và phát sinh `StorageUnavailable` khi không thể lưu.
- `make_submission_id` tạo định danh mới phía máy chủ.
- Ví dụ kiểm tra **cấu trúc**; quyền nộp một bài và tính hợp lệ của trạng thái bài học phải được kiểm tra bổ sung ở lớp ứng dụng thật.
- `attempt_key` được lưu làm metadata nhưng **chưa** thực hiện chống lặp bằng giao dịch/unique constraint.

### 12.1. Bộ phân tích và kiểm tra ranh giới

~~~python
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import re


MAX_BODY_BYTES = 8 * 1024
MAX_ANSWER_POINTS = 2000
LESSON_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
ATTEMPT_RE = re.compile(r"[A-Za-z0-9_-]{8,64}")
REQUIRED = {"lesson_id", "answer"}
ALLOWED = REQUIRED | {"attempt_key"}


@dataclass(frozen=True)
class SubmitCommand:
    lesson_id: str
    answer: str
    attempt_key: str | None


class BoundaryError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


class StorageUnavailable(Exception):
    pass


def object_without_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def reject_nonstandard_constant(value):
    # Từ chối NaN, Infinity, -Infinity của JSON mở rộng.
    raise ValueError("Non-standard JSON constant")


def parse_submit_body(raw: bytes) -> SubmitCommand:
    if type(raw) is not bytes:
        raise BoundaryError(
            400, "INVALID_BODY", "Body phải là bytes"
        )
    if len(raw) > MAX_BODY_BYTES:
        raise BoundaryError(
            413, "BODY_TOO_LARGE", "Body vượt giới hạn 8 KiB"
        )

    try:
        text = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise BoundaryError(
            400, "INVALID_UTF8", "Body không phải UTF-8 hợp lệ"
        ) from exc

    try:
        payload = json.loads(
            text,
            object_pairs_hook=object_without_duplicate_keys,
            parse_constant=reject_nonstandard_constant,
        )
    except (ValueError, RecursionError) as exc:
        raise BoundaryError(
            400, "INVALID_JSON", "Body phải là JSON hợp lệ"
        ) from exc

    if type(payload) is not dict:
        raise BoundaryError(
            422, "INVALID_SHAPE", "Body phải là JSON object"
        )

    if not REQUIRED.issubset(payload):
        raise BoundaryError(
            422, "MISSING_FIELD", "Thiếu lesson_id hoặc answer"
        )

    if set(payload) - ALLOWED:
        raise BoundaryError(
            422, "UNKNOWN_FIELD", "Có trường ngoài hợp đồng"
        )

    lesson_id = payload["lesson_id"]
    if (
        type(lesson_id) is not str
        or LESSON_RE.fullmatch(lesson_id) is None
    ):
        raise BoundaryError(
            422, "INVALID_LESSON_ID",
            "lesson_id không đúng định dạng",
        )

    answer = payload["answer"]
    if (
        type(answer) is not str
        or not answer.strip()
        or len(answer) > MAX_ANSWER_POINTS
        or "\x00" in answer
    ):
        raise BoundaryError(
            422, "INVALID_ANSWER",
            "answer phải có nội dung và tối đa 2000 điểm mã",
        )

    # JSON có thể chứa escape của một mã surrogate đứng lẻ.
    # Không để chuỗi không mã hóa được thành UTF-8 đi vào lưu trữ.
    try:
        answer.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise BoundaryError(
            422, "INVALID_UNICODE", "answer có Unicode không hợp lệ"
        ) from exc

    # Nếu có trường attempt_key, null KHÔNG được chấp nhận.
    attempt_key = None
    if "attempt_key" in payload:
        attempt_key = payload["attempt_key"]
        if (
            type(attempt_key) is not str
            or ATTEMPT_RE.fullmatch(attempt_key) is None
        ):
            raise BoundaryError(
                422, "INVALID_ATTEMPT_KEY",
                "attempt_key phải gồm 8–64 ký tự hợp lệ",
            )

    return SubmitCommand(
        lesson_id=lesson_id,
        answer=answer,  # giữ nội dung; không strip() khi lưu
        attempt_key=attempt_key,
    )
~~~

**Những điểm quan trọng của mã:**

- Giới hạn **byte trước khi parse** để tránh tiêu thụ tài nguyên từ body quá lớn.
- Giải mã UTF-8 nghiêm ngặt thay vì âm thầm thay ký tự lỗi.
- Từ chối **khóa JSON trùng nhau**, tránh các tầng phần mềm hiểu cùng payload theo những giá trị khác nhau.
- Từ chối `NaN`/`Infinity` dạng hằng JSON không chuẩn.
- Kiểm tra object gốc, trường bắt buộc, trường lạ và **kiểu chính xác**.
- Không cho client đưa `learner_id` qua payload.
- Giữ nguyên câu trả lời sau khi dùng `strip()` chỉ để kiểm tra không hoàn toàn rỗng.
- Từ chối chuỗi có mã surrogate đứng lẻ dù ký tự ấy được viết bằng escape trong JSON và parser đã đọc được.

**Giới hạn còn lại:** ví dụ chưa áp dụng schema validator tổng quát, không xác định số lượng phần tử tối đa cho mọi cấu trúc lồng sâu, không kiểm tra mọi dạng ký tự điều khiển hoặc sự tồn tại của `lesson_id` trong DB. Một hệ thống sản xuất cần các kiểm tra phù hợp với ngữ cảnh và công nghệ triển khai.

### 12.2. Tạo phản hồi và xử lý kết quả lưu

~~~python
def json_response(status: int, value: dict) -> tuple[int, bytes]:
    body = json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return status, body


def error_response(
    status: int, code: str, message: str
) -> tuple[int, bytes]:
    return json_response(
        status,
        {"error": {"code": code, "message": message}},
    )


def handle_submit(
    raw_body: bytes,
    content_type: str,
    authenticated_learner_id: str | None,
    save_record,
    make_submission_id,
    now: datetime,
) -> tuple[int, bytes]:
    # Danh tính đã được middleware xác thực ngoài hàm này.
    if authenticated_learner_id is None:
        return error_response(
            401, "UNAUTHENTICATED", "Cần đăng nhập"
        )

    media_type = content_type.split(";", 1)[0].strip().lower()
    if media_type != "application/json":
        return error_response(
            415, "UNSUPPORTED_MEDIA_TYPE",
            "Content-Type phải là application/json",
        )

    try:
        command = parse_submit_body(raw_body)
    except BoundaryError as exc:
        return error_response(exc.status, exc.code, exc.message)

    # Trong ứng dụng thật: kiểm tra bài có tồn tại, đang mở,
    # người học có quyền, và xử lý attempt_key trong giao dịch.
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Thời gian máy chủ phải có múi giờ")

    created_at = (
        now.astimezone(timezone.utc)
        .isoformat()
        .replace("+00:00", "Z")
    )
    submission_id = make_submission_id()

    record = {
        "submission_id": submission_id,
        "learner_id": authenticated_learner_id,
        "lesson_id": command.lesson_id,
        "answer": command.answer,
        "attempt_key": command.attempt_key,
        "created_at": created_at,
    }

    try:
        save_record(record)
    except StorageUnavailable:
        return error_response(
            503, "STORAGE_UNAVAILABLE",
            "Tạm thời không thể lưu bài nộp",
        )

    # Chỉ xác nhận thành công sau khi save_record trả về.
    return json_response(
        201,
        {
            "status": "accepted",
            "submission_id": submission_id,
            "received_at": created_at,
        },
    )
~~~

Hàm trả `(HTTP status, response bytes)` thay vì trực tiếp khởi chạy một HTTP server. Trong framework thật, tầng vận chuyển sẽ bổ sung `Content-Type: application/json; charset=utf-8`, header cache phù hợp và gửi byte ra mạng.

Ở phần minh họa, **lỗi lưu được mô hình hóa bằng `StorageUnavailable`**. Với DB thực, callback phải phân loại lỗi đúng, hoàn tất giao dịch hoặc rollback. Các lỗi bất ngờ khác nên được bắt tại tầng xử lý lỗi chung, ghi log an toàn và trả 5xx chung; không hiển thị stack trace cho client.

### 12.3. Tự kiểm thử hợp đồng

~~~python
from datetime import datetime, timezone
import json


saved = []
body = json.dumps(
    {
        "lesson_id": "logic-and-reasoning-007",
        "answer": "Lập luận cần có giả thiết rõ.",
        "attempt_key": "client-req-001",
    },
    ensure_ascii=False,
).encode("utf-8")

status, response_body = handle_submit(
    raw_body=body,
    content_type="application/json; charset=utf-8",
    authenticated_learner_id="learner-001",
    save_record=saved.append,  # demo trong RAM, chưa bền vững
    make_submission_id=lambda: "sub-001",
    now=datetime(2026, 11, 29, 8, 30, tzinfo=timezone.utc),
)

response = json.loads(response_body.decode("utf-8"))
assert status == 201
assert response["status"] == "accepted"
assert response["submission_id"] == "sub-001"
assert saved[0]["learner_id"] == "learner-001"
assert "answer" not in response

# Không nhận trường định danh do client tự gửi.
bad_identity = (
    b'{"lesson_id":"logic-and-reasoning-007",'
    b'"answer":"ok","learner_id":"other-person"}'
)
status, _ = handle_submit(
    bad_identity, "application/json", "learner-001",
    saved.append, lambda: "sub-002",
    datetime(2026, 11, 29, tzinfo=timezone.utc),
)
assert status == 422
assert len(saved) == 1

# JSON sai cú pháp.
status, _ = handle_submit(
    b'{"answer":', "application/json", "learner-001",
    saved.append, lambda: "sub-003",
    datetime(2026, 11, 29, tzinfo=timezone.utc),
)
assert status == 400
assert len(saved) == 1

# Trường hợp không có danh tính đã xác thực.
status, _ = handle_submit(
    body, "application/json", None,
    saved.append, lambda: "sub-004",
    datetime(2026, 11, 29, tzinfo=timezone.utc),
)
assert status == 401
assert len(saved) == 1
~~~

Các phép `assert` là **mã thực hành để người học chạy**, không phải báo cáo rằng đã thực thi kiểm thử trong dự án. `saved.append` chỉ lưu trong một danh sách demo. Ứng dụng thật cần kho lưu trữ bền vững, giao dịch, phân quyền và idempotency phù hợp.

## 13. Kiểm tra hợp đồng đầu ra quan trọng không kém đầu vào

Nhiều người tập trung vào validation khi nhận dữ liệu nhưng quên rằng **đầu ra cũng là hợp đồng**. Consumer cần biết:

- Thành công hay thất bại?
- Kiểu và tên trường được trả có ổn định không?
- Trường nào có thể thiếu hoặc `null`?
- Có bao gồm thông tin không được phép tiết lộ không?
- Số lớn, thời gian và chuỗi được mã hóa thế nào?
- Dữ liệu được phép lưu cache trong bao lâu?
- Khi có lỗi, consumer dựa vào status và code nào?

### 13.1. Đừng trả về toàn bộ đối tượng nội bộ

Giả sử đối tượng lưu trong DB chứa:

~~~text
submission_id
learner_id
answer
created_at
internal_review_status
reviewer_notes
access_token_hash
~~~

Nếu trả trực tiếp mọi trường bằng một cơ chế serialize tự động, có thể vô tình làm lộ **dữ liệu nội bộ hoặc nhạy cảm**. Nên tạo **response DTO** với danh sách trường được cho phép, như `submission_id`, `status`, `received_at`.

### 13.2. Tuần tự hóa là một ranh giới nữa

`json.dumps` chuyển cấu trúc Python thành JSON; nó không tự quyết định trường nào người dùng được quyền xem. Với đầu ra HTML, SQL hoặc shell, còn cần xử lý theo **ngữ cảnh xuất dữ liệu** (xem phần bảo mật).

Đừng dùng cùng một hàm “escape mọi thứ” cho tất cả đầu ra. JSON, HTML, URL, SQL và lệnh shell có quy tắc khác nhau.

### 13.3. Ổn định của hợp đồng phản hồi

Khi ứng dụng đổi tên `submission_id` thành `id`, client cũ có thể không đọc được nữa. Những thay đổi cấu trúc đầu ra phải được quản lý giống đầu vào: versioning khi cần, chính sách tương thích, kiểm thử contract và phối hợp triển khai.

## 14. CLI: parse tham số và tách stdout với stderr

Đầu vào dòng lệnh không tự động có kiểu đúng. Tham số `--limit 50` từ shell được truyền dưới dạng chuỗi và cần được kiểm tra.

~~~python
import argparse
import sys


def parse_args(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--limit",
        type=int,
        required=True,
        help="Số kết quả tối đa: 1..1000",
    )
    args = parser.parse_args(argv)
    if not 1 <= args.limit <= 1000:
        parser.error("--limit phải nằm trong [1, 1000]")
    return args


def main(argv=None) -> int:
    args = parse_args(argv)
    print(f"Sẽ xuất tối đa {args.limit} kết quả")
    return 0


if __name__ == "__main__":
    sys.exit(main())
~~~

`argparse` xử lý cú pháp và chuyển đổi sang số nguyên; kiểm tra **miền giá trị** vẫn do chương trình thực hiện.

### 14.1. Ba kênh đầu ra khác nhau

- **stdout**: dữ liệu kết quả chính của chương trình; có thể được chuyển tiếp bằng pipe.
- **stderr**: thông báo lỗi/chẩn đoán; không nên trộn vào dữ liệu có cấu trúc trên stdout.
- **Mã thoát**: thường 0 nghĩa là thành công, khác 0 nghĩa là có lỗi; ý nghĩa chi tiết cần được hợp đồng CLI quy định.

Nếu CLI được dùng trong pipeline:

~~~text
program-a | program-b
~~~

việc in banner, log hay tiến trình vào stdout có thể làm `program-b` phân tích sai dữ liệu. Một CLI nghiêm túc nên công bố rõ **định dạng đầu ra**, chế độ máy đọc được và quy tắc lỗi.

## 15. Tệp và CSV: không nên tự tách chuỗi bằng dấu phẩy

Khi đọc tệp, ranh giới đầu vào gồm **đường dẫn**, **encoding**, **định dạng**, **schema** và **kích thước**.

Ví dụ CSV:

~~~csv
learner_id,score,comment
L01,90,"Làm tốt, trình bày rõ"
L02,0,"Cần bổ sung"
~~~

Tự viết `line.split(",")` sẽ tách nhầm dấu phẩy bên trong dấu ngoặc kép. CSV còn có thể chứa **xuống dòng trong trường đã quote**, ký tự Unicode, escape và giá trị thiếu.

~~~python
import csv


def parse_score_row(row: dict[str, str]) -> tuple[str, int]:
    if set(row) != {"learner_id", "score", "comment"}:
        raise ValueError("Cấu trúc cột không đúng hợp đồng")

    learner_id = row["learner_id"]
    if not learner_id:
        raise ValueError("Thiếu learner_id")

    try:
        score = int(row["score"])
    except (TypeError, ValueError) as exc:
        raise ValueError("score phải là số nguyên") from exc

    if not 0 <= score <= 100:
        raise ValueError("score phải nằm trong [0, 100]")

    return learner_id, score


def read_scores(file_path):
    with open(file_path, newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        expected = ["learner_id", "score", "comment"]
        if reader.fieldnames != expected:
            raise ValueError("Header không đúng cấu trúc mong đợi")
        for row in reader:
            yield parse_score_row(row)
~~~

**Giới hạn của ví dụ:** `int(" 90 ")` vẫn được Python chấp nhận; nếu hợp đồng cấm khoảng trắng quanh số, phải kiểm tra trước khi chuyển đổi. Cũng cần đặt **giới hạn độ dài trường, số dòng và tổng byte** cho tệp không đáng tin.

### 15.1. Không nhầm điểm 0 với thiếu điểm

Trong CSV, chuỗi `"0"` hợp lệ cho điểm 0. Chuỗi rỗng `""` không hợp lệ cho một trường bắt buộc trong ví dụ. Cách chuyển đổi bằng `int` cộng kiểm tra miền giá trị giúp phân biệt, thay vì coi mọi giá trị falsy là “không có”.

### 15.2. Xử lý nhiều dòng lỗi

Với tệp lớn, có hai chính sách thường gặp:

1. **Fail fast**: dừng ngay khi gặp bản ghi sai. Phù hợp khi bắt buộc toàn bộ tệp hợp lệ.
2. **Thu thập lỗi có giới hạn**: tiếp tục đọc một số dòng, ghi báo cáo lỗi với số dòng và mã lỗi, nhưng không nhập các bản ghi sai.

Nếu tiếp tục khi lỗi, phải quy định **có lưu các dòng hợp lệ trước đó không** hay xử lý cả tệp theo một giao dịch. Không được để hệ thống “nửa thành công” mà caller không biết.

## 16. Đường dẫn, biến môi trường và cấu hình cũng là đầu vào

### 16.1. Biến môi trường được đọc dưới dạng chuỗi

~~~python
import os


def read_worker_count() -> int:
    raw = os.environ.get("WORKER_COUNT", "4")
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError("WORKER_COUNT phải là số nguyên") from exc
    if not 1 <= value <= 64:
        raise ValueError("WORKER_COUNT phải nằm trong [1, 64]")
    return value
~~~

Không xem giá trị `"false"` là Boolean chỉ vì tên biến nghe như cờ; cần **parse theo hợp đồng rõ**. Không ghi log nguyên văn biến môi trường có thể chứa mật khẩu, token hoặc khóa.

### 16.2. Đường dẫn do người dùng cung cấp

Nếu ứng dụng cho tải tệp từ một thư mục cố định, không được nối chuỗi tùy tiện rồi mở trực tiếp:

~~~text
root = "/app/uploads"
user_path = "../../private/secret.txt"
~~~

Đường dẫn có thể **thoát khỏi thư mục cho phép** (*path traversal*). Một cách kiểm tra cơ bản:

~~~python
from pathlib import Path


def under_allowed_root(root_dir: str, user_name: str) -> Path:
    root = Path(root_dir).resolve(strict=True)
    candidate = (root / user_name).resolve(strict=False)
    if not candidate.is_relative_to(root):
        raise ValueError("Đường dẫn vượt thư mục cho phép")
    return candidate
~~~

Ví dụ dùng `Path.is_relative_to` có từ Python 3.9. **Giới hạn bảo mật:** kiểm tra rồi mở tệp là hai thao tác riêng nên có thể xảy ra **race condition** nếu có tiến trình khác thay symlink giữa hai bước. Khi cần bảo đảm mạnh, phải dùng các API mở tệp an toàn tương ứng với hệ điều hành, quyền hạn tối thiểu và chính sách symlink.

## 17. Kiểm tra đầu vào không thay thế chống injection

Validation giúp từ chối dữ liệu sai hợp đồng nhưng **không phải** một biện pháp duy nhất chống chèn lệnh.

### 17.1. SQL: tham số hóa thay vì nối câu lệnh

**Không nên làm:**

~~~python
# Sai: nối trực tiếp dữ liệu ngoài vào cú pháp SQL.
query = "SELECT * FROM lessons WHERE lesson_id = '" + lesson_id + "'"
~~~

**Nên dùng câu lệnh tham số hóa:**

~~~python
# Ví dụ cú pháp placeholder '?' của sqlite3.
cursor.execute(
    "SELECT lesson_id FROM lessons WHERE lesson_id = ?",
    (lesson_id,),
)
~~~

Hệ quản trị xử lý dữ liệu tham số như **giá trị**, không phải như một phần cú pháp SQL. Placeholder khác nhau giữa các driver DB-API và hệ quản trị; không được copy dấu `?` cho mọi driver.

Regex kiểm tra ID không thay thế được tham số hóa. Một khi câu truy vấn có tham số hóa đúng, cả dữ liệu với dấu nháy hoặc ký tự đặc biệt cũng không được phép phá cấu trúc câu SQL.

### 17.2. HTML: escape theo ngữ cảnh đầu ra

Nếu phản hồi đưa nội dung học viên vào trang HTML, cần **HTML escaping** ở đúng vị trí:

~~~python
from html import escape

user_text = '<script>alert("x")</script>'
safe_text_node = escape(user_text, quote=True)
~~~

Đoạn mã trên phù hợp với **nội dung text node hoặc một số ngữ cảnh attribute có quote đúng cách**, nhưng **không phải bộ mã hóa vạn năng** cho nội dung JavaScript, CSS hay URL. Tốt hơn nên dùng template engine có autoescaping hoặc API DOM an toàn theo ngữ cảnh.

### 17.3. Shell: không ghép chuỗi lệnh

Không truyền chuỗi lệnh shell được ghép từ đầu vào người dùng vào `shell=True` nếu không có lý do và cơ chế an toàn rõ ràng.

~~~python
import subprocess

subprocess.run(
    ["my-tool", "--input", trusted_file_path],
    check=True,
    shell=False,
)
~~~

Truyền danh sách đối số giúp tránh **shell metacharacter injection** trong nhiều tình huống. Tuy nhiên chương trình đích vẫn có thể hiểu giá trị bắt đầu bằng `-` là **một option**; phải xem giao thức CLI (ví dụ hỗ trợ `--`) và kiểm tra đường dẫn/đối số nếu cần.

### 17.4. Phân quyền luôn là kiểm tra riêng

Dù `learner_id` do client gửi trông hợp lệ, **không được** dùng nó làm danh tính đang đăng nhập. Danh tính phải đến từ cơ chế xác thực, còn quyền làm việc với `lesson_id` được đánh giá theo chính sách máy chủ.

**Thông điệp cần nhớ:** validation, parameterization, output encoding, authentication và authorization là **các lớp bảo vệ khác nhau**.

## 18. Cơ sở dữ liệu: kiểm tra ở ứng dụng và ràng buộc ở nơi lưu

Một API có thể kiểm tra dữ liệu trước khi gọi DB, nhưng khi nhiều yêu cầu cùng lúc, kiểm tra “khóa này chưa tồn tại” **không bảo đảm** khóa vẫn chưa tồn tại tới lúc INSERT.

Ví dụ, hai request đồng thời cùng hỏi “đã có `attempt_key` chưa?” rồi đều thấy chưa có. Cả hai có thể cùng cố tạo một bản ghi.

### 18.1. Ràng buộc duy nhất để chống race

Có thể đặt một ràng buộc duy nhất theo cặp học viên và khóa gửi lặp, **khi hợp đồng nghiệp vụ cho phép**:

~~~sql
CREATE TABLE submissions (
    submission_id VARCHAR(64) PRIMARY KEY,
    learner_id VARCHAR(64) NOT NULL,
    lesson_id VARCHAR(128) NOT NULL,
    attempt_key VARCHAR(64),
    answer_text TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    UNIQUE (learner_id, attempt_key)
);
~~~

Đoạn SQL chỉ minh họa một thiết kế. Quy tắc xử lý `NULL` trong `UNIQUE`, kiểu thời gian và cú pháp chỉ mục có thể **khác giữa các hệ quản trị**. Cần kiểm tra cụ thể nếu `attempt_key` là tùy chọn; đôi khi cần unique index có điều kiện.

Nếu yêu cầu **idempotency**, chỉ thêm `UNIQUE` vẫn chưa đủ: phải định nghĩa khi nhận lại cùng khóa và payload giống/khác, cách trả lại kết quả cũ, trạng thái giao dịch đang xử lý và thời gian lưu khóa.

### 18.2. Giao dịch và hậu điều kiện

Hợp đồng có thể là: “Trả 201 khi bản ghi được lưu thành công theo mức bảo đảm của kho dữ liệu”. Nếu transaction thất bại, rollback trước khi báo lỗi. Nếu hệ thống cần phát một sự kiện sau ghi, phải cân nhắc tình huống **ghi DB thành công nhưng phát sự kiện thất bại**, ví dụ dùng **transactional outbox** theo thiết kế phù hợp.

Đây là ranh giới giữa **lập trình căn bản** và **thiết kế hệ thống**: không chỉ kiểu dữ liệu đúng, mà cả tác động của thao tác phải đúng.

## 19. API và mạng: hợp đồng còn bao gồm transport

Từ góc nhìn client, một yêu cầu HTTP không chỉ có JSON body. Nó còn có:

- **Method**: POST, GET, PUT, PATCH, DELETE.
- **Path** và **query parameters**.
- **Headers**: Content-Type, Accept, Authorization, idempotency key.
- **Giới hạn kích thước** và thời gian chờ.
- **Mã trạng thái** và response headers.

### 19.1. Không tin Content-Type một cách tuyệt đối

Header `Content-Type: application/json` là **khai báo từ phía gửi**, không bảo đảm body là JSON hợp lệ. Cần kiểm tra loại nội dung **và** thực sự giải mã/parse.

Ngược lại, nếu body là JSON hợp lệ mà client gửi `Content-Type: text/plain`, API có thể từ chối bằng 415 theo hợp đồng của nó.

### 19.2. Giới hạn tài nguyên cần đặt nhiều lớp

Ngoài giới hạn 8 KiB của ví dụ:

- Reverse proxy hoặc gateway giới hạn body trước khi chuyển tới ứng dụng.
- Ứng dụng kiểm tra byte và chiều sâu cấu trúc.
- Rate limiter giới hạn số request theo danh tính/IP theo chính sách.
- Bộ đọc dữ liệu có timeout hợp lý.
- DB và message broker có cơ chế backpressure, giới hạn hàng chờ và thời gian xử lý.

Một parser đúng cú pháp vẫn có thể tiêu thụ nhiều CPU/RAM nếu nhận cấu trúc lồng quá sâu hoặc lặp một lượng lớn phần tử. **Kiểm tra giới hạn phải diễn ra sớm**, lý tưởng trước khi tải hết payload vào RAM đối với dữ liệu lớn.

### 19.3. Gửi lại không đồng nghĩa yêu cầu mới

Client có thể retry khi mạng timeout dù server đã nhận và xử lý thành công. Nếu API tạo bản ghi mới ở mọi retry, dữ liệu có thể bị nhân đôi. `attempt_key` hoặc header idempotency key giúp thiết kế xử lý lặp, nhưng phải có **lưu trữ và kiểm tra nguyên tử**.

## 20. Dữ liệu qua hàng đợi: schema, thứ tự và replay

Một thông điệp sự kiện cũng là đầu vào ở ranh giới dịch vụ. Consumer cần xác minh:

- Loại sự kiện và phiên bản schema.
- Trường bắt buộc và giá trị hợp lệ.
- Định danh sự kiện và cơ chế chống xử lý lặp.
- Chính sách khi gặp message không xử lý được.
- Cách cập nhật trạng thái trong giao dịch.

**Message hợp lệ không có nghĩa message đến đúng thứ tự.** Mạng, retry và nhiều worker có thể làm thông điệp tới trễ hoặc được xử lý nhiều lần.

Nếu hệ thống phát triển định dạng từ v1 sang v2, một consumer mới có thể cần đọc lại **dữ liệu cũ**. Schema evolution, hợp đồng tương thích và dữ liệu mẫu theo phiên bản cần được kiểm thử riêng.

### 20.1. Xử lý lỗi message không hợp lệ

Trong consumer, ba lựa chọn phổ biến:

1. **Retry** nếu lỗi tạm thời như DB chưa sẵn sàng.
2. **Dead-letter queue/quarantine** nếu message không thể xử lý theo schema, để điều tra.
3. **Bỏ qua có kiểm soát** khi hợp đồng rõ cho phép, kèm log/metric phù hợp.

Không nên retry vô hạn một JSON sai cú pháp, vì nó sẽ không tự trở thành hợp lệ khi đọc lại.

## 21. Kiểm tra dữ liệu và độ phức tạp

Validation cũng tiêu tốn tài nguyên. Gọi:

- \(B\): số byte đầu vào.
- \(n\): số phần tử hoặc trường cần duyệt.
- \(L\): độ dài chuỗi cần kiểm tra.

Một số giới hạn thường gặp:

| Công việc | Chi phí theo mô hình |
| --- | --- |
| Xem `len(raw_bytes)` đã có sẵn | O(1) |
| Giải mã UTF-8 của B byte | O(B) |
| Parse JSON thông thường | Thường O(B) với parser tuyến tính và giả định phù hợp |
| Kiểm tra chuỗi dài L ký tự | Thường O(L) |
| Duyệt và xác thực n bản ghi | Thường O(n) nếu mỗi bản ghi có kích thước giới hạn |
| Kiểm tra khóa tồn tại qua DB | Phụ thuộc chỉ mục, I/O và phân bố khóa |
| Kiểm tra tính duy nhất của n ID bằng set | O(n) kỳ vọng, O(u) bộ nhớ cho u khóa phân biệt |

**Không coi mọi regex là O(L):** một số mẫu regex có backtracking phức tạp có thể chạy rất chậm trên chuỗi được tạo đặc biệt. Với dữ liệu từ bên ngoài, nên dùng mẫu đơn giản, engine/thuật toán phù hợp, giới hạn chiều dài và kiểm thử trường hợp bất lợi.

### 21.1. Validation trước hay sau khi xây đối tượng?

Tạo hàng triệu đối tượng từ một body lớn **rồi mới** kiểm tra giới hạn có thể lãng phí CPU/RAM hoặc cho phép từ chối quá muộn. Vì thế:

1. Kiểm tra kích thước byte trước khi parse nếu có thể.
2. Đặt giới hạn độ sâu/số phần tử theo rủi ro.
3. Parse bằng thư viện phù hợp.
4. Kiểm tra schema và kiểu trước khi xây đối tượng nghiệp vụ.
5. Xử lý dưới dạng stream/lô nếu dữ liệu rất lớn.

Đối với tệp vài gigabyte, nên cân nhắc đọc theo dòng/bản ghi và ghi kết quả theo luồng thay vì nạp toàn bộ vào RAM.

## 22. Bất biến và thiết kế theo hợp đồng

Kiểm tra ranh giới có giá trị khi nó biến một đầu vào không chắc chắn thành **trạng thái có bất biến rõ ràng**.

Với `SubmitCommand`, sau khi `parse_submit_body` trả về:

1. `lesson_id` là chuỗi đúng định dạng.
2. `answer` là chuỗi có nội dung, không quá 2.000 điểm mã và không có NUL.
3. `attempt_key` là `None` hoặc một chuỗi đúng định dạng.
4. Không có trường client nào ngoài hợp đồng được đưa vào đối tượng.

Đó là **hậu điều kiện của hàm parse/validate**.

Nhưng để tạo một bài nộp hợp lệ còn cần tiền điều kiện của lớp ứng dụng:

- Người học đã xác thực và có quyền nộp.
- Bài học tồn tại, đang mở.
- Không vi phạm quy tắc số lượt nộp hoặc idempotency.

Và sau khi lưu, hậu điều kiện là: **bản ghi tồn tại theo hợp đồng lưu trữ**, hoặc lỗi được báo rõ và không xác nhận thành công.

### 22.1. Fail fast hay gom lỗi?

- **Fail fast**: dừng ngay tại lỗi đầu tiên; đơn giản, giảm công việc không cần thiết, hợp với parser và điều kiện an toàn.
- **Gom lỗi**: kiểm tra nhiều trường và trả danh sách lỗi; giúp người dùng sửa biểu mẫu trong một lượt.

Gom lỗi cần giới hạn **số lỗi**, không lộ dữ liệu nhạy cảm và đảm bảo lỗi không phụ thuộc thứ tự kiểm tra một cách khó hiểu. Không được tiếp tục thực hiện **tác động nghiệp vụ** sau khi phát hiện đầu vào không hợp lệ.

## 23. Chiến lược kiểm thử ranh giới chương trình

Không chỉ thử ví dụ thành công. Một bộ kiểm thử cần bao phủ **cú pháp, kiểu, giá trị biên, bảo mật, trạng thái và tác động**.

### 23.1. Bảng ca thử cho API nộp bài

| Ca thử | Dữ liệu/thực trạng | Kỳ vọng |
| --- | --- | --- |
| Hợp lệ | JSON đúng, lesson ID đúng mẫu, answer có nội dung | 201 sau khi lưu |
| Chưa đăng nhập | Không có danh tính đã xác thực | 401, không lưu |
| Sai Content-Type | `text/plain` | 415 |
| Body quá 8 KiB | 8.193 byte | 413 |
| UTF-8 lỗi | Byte không giải mã được | 400 |
| JSON lỗi | Thiếu dấu ngoặc hoặc dấu nháy | 400 |
| Khóa JSON trùng | Hai trường `answer` cùng tên | 400 |
| JSON gốc là array | `[]` | 422 |
| Thiếu answer | Chỉ có `lesson_id` | 422 |
| `answer: null` | Sai kiểu | 422 |
| `answer: "   "` | Chỉ khoảng trắng | 422 |
| Điểm mã quá giới hạn | Answer có 2.001 điểm mã | 422 |
| Trường lạ | Client gửi `learner_id` | 422 |
| `attempt_key: null` | Trường có nhưng null | 422 |
| Lưu không thành công | Callback phát `StorageUnavailable` | 503, không gửi `accepted` |
| Không có quyền nộp | Danh tính hợp lệ nhưng bài bị khóa | 403 hoặc trạng thái theo hợp đồng |
| Gửi lại cùng khóa | Cùng `attempt_key` và payload | Kết quả theo hợp đồng idempotency, không tạo trùng |

Các dòng cuối cần **lớp nghiệp vụ và DB thực tế**, không được xem là đã được hàm parse trong phần 12 hiện thực đầy đủ.

### 23.2. Kiểm thử tính chất

Ngoài ca cố định, có thể phát biểu những tính chất cần luôn đúng:

- Nếu `parse_submit_body` trả `SubmitCommand`, `lesson_id` phải khớp regex hợp đồng.
- Khi payload sai, **không gọi** callback lưu.
- Khi không có danh tính đã xác thực, không trả phản hồi thành công.
- Khi đã trả 201, callback lưu phải được gọi thành công trước đó trong ví dụ đồng bộ.
- Response thành công không chứa `answer` hay trường nội bộ không được phép công bố.
- Không có JSON với khóa trùng được chấp nhận khi chính sách yêu cầu khóa duy nhất.

Kiểm thử theo tính chất có thể dùng dữ liệu sinh ngẫu nhiên, fuzzing hoặc bộ phản ví dụ để phát hiện những trường hợp mà người viết chưa nghĩ tới.

### 23.3. Ranh giới 8 KiB

Một số kiểm tra thực hành:

~~~python
valid = (
    b'{"lesson_id":"logic-and-reasoning-007",'
    b'"answer":"Hop le"}'
)
assert parse_submit_body(valid).answer == "Hop le"

try:
    parse_submit_body(b"x" * 8193)
except BoundaryError as exc:
    assert exc.status == 413
else:
    raise AssertionError("Phải chặn body quá lớn")

try:
    parse_submit_body(b"[]")
except BoundaryError as exc:
    assert exc.status == 422
else:
    raise AssertionError("Phải chặn JSON gốc là array")

try:
    parse_submit_body(
        b'{"lesson_id":"logic-and-reasoning-007",'
        b'"answer":"OK","answer":"Khac"}'
    )
except BoundaryError as exc:
    assert exc.code == "INVALID_JSON"
else:
    raise AssertionError("Phải từ chối khóa JSON trùng")
~~~

Các đoạn `assert` được cung cấp để người học chạy và mở rộng; chúng **chưa được thực thi trong bài viết**.

## 24. Những lỗi thường gặp và cách tránh

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| “JSON parse được thì tin được” | Sai kiểu, sai miền giá trị | Kiểm tra schema và nghiệp vụ |
| Tin `learner_id` do client gửi | Có thể giả mạo danh tính | Lấy danh tính từ xác thực máy chủ |
| Dùng `if not value` cho mọi trường | Nhầm 0/False với thiếu | Kiểm tra hiện diện và kiểu |
| Tự ép kiểu mọi chuỗi thành số | Che giấu dữ liệu sai hợp đồng | Chuyển đổi có quy tắc, báo lỗi rõ |
| Dùng `float` tùy ý cho tiền | Sai số, nhầm đơn vị | Dùng kiểu số và đơn vị rõ |
| Quên giới hạn byte | Có thể cạn bộ nhớ/CPU | Chặn tại gateway và ứng dụng |
| Coi `len(text)` là số byte UTF-8 | Giới hạn payload sai với tiếng Việt | Tách giới hạn byte và điểm mã |
| `strip()` rồi lưu nguyên thành phần đã strip | Có thể thay đổi mã nguồn/câu trả lời | Chỉ chuẩn hóa khi hợp đồng cho phép |
| Dùng regex bất kỳ với dữ liệu rất dài | Có thể tạo chậm do backtracking | Mẫu an toàn, giới hạn chiều dài |
| Ghép SQL từ chuỗi ngoài | SQL injection | Query tham số hóa |
| Escape HTML một lần rồi dùng ở mọi ngữ cảnh | Có thể vẫn bị XSS | Output encoding theo ngữ cảnh |
| Nối đường dẫn tự do | Path traversal | Giới hạn root, dùng API tệp an toàn |
| In raw token/body vào log lỗi | Rò rỉ dữ liệu | Log tối thiểu, che thông tin nhạy cảm |
| Báo 201 trước khi lưu xong | Client tưởng dữ liệu đã được ghi | Định nghĩa hậu điều kiện và xử lý giao dịch |
| Chỉ kiểm tra ID chưa trùng ở ứng dụng | Race condition khi yêu cầu đồng thời | Unique constraint và giao dịch |
| Nhầm 401 và 403 | Client không biết cần đăng nhập hay thiếu quyền | Công bố quy tắc status nhất quán |
| Coi thử vài input hợp lệ là đủ | Bỏ sót lỗi biên, sai kiểu, dữ liệu độc hại | Test ma trận và fuzzing có kiểm soát |
| Chỉ validate đầu vào, không kiểm tra phản hồi | Lộ trường nội bộ, lỗi tương thích | Response DTO, schema/contract test |

## 25. Bài tập tự luyện

### Bài 1 — Xác định ranh giới

Một chương trình nhận tệp CSV, kiểm tra từng dòng, lưu bản ghi vào DB và xuất báo cáo JSON. Hãy liệt kê **ít nhất bốn ranh giới** và những kiểu lỗi cần kiểm tra tại mỗi ranh giới.

### Bài 2 — Thiết kế hợp đồng

Thiết kế hợp đồng cho API nhận `student_id`, `quiz_id` và `score` từ một **dịch vụ chấm điểm đã được xác thực**. Quy định trường bắt buộc, kiểu, miền điểm, quyền gửi, cách xử lý mã không tồn tại và phản hồi lỗi.

### Bài 3 — Dữ liệu thiếu và falsy

Cho `{"score": 0}`, `{"score": null}` và `{}`. Vì sao `if not payload.get("score")` không phân biệt được đúng ba trường hợp? Viết kiểm tra kiểu và hiện diện chính xác.

### Bài 4 — Byte và ký tự

Vì sao chuỗi `"Học"` có số byte UTF-8 khác số điểm mã Unicode? Một API giới hạn body 8.192 byte nên kiểm tra ở đâu? Một trường answer giới hạn 2.000 điểm mã nên kiểm tra ở đâu?

### Bài 5 — Giới hạn regex

Hãy thay đổi mẫu `LESSON_RE` để chỉ chấp nhận mã gồm **chữ thường và số**, không có dấu nối. Viết tối thiểu năm test hợp lệ và không hợp lệ.

### Bài 6 — Phân quyền không phải validation

Một người học gửi `lesson_id` đúng mẫu và một `answer` hợp lệ nhưng không có quyền vào bài học ấy. Tại sao parser không thể quyết định toàn bộ kết quả? Lớp nào phải xử lý?

### Bài 7 — Chống JSON không chuẩn

Giải thích vì sao `{"score": NaN}` không phải JSON chuẩn và vì sao một parser mặc định có thể cần cấu hình để từ chối. Nếu chấp nhận số thực, cần kiểm tra thêm điều gì?

### Bài 8 — Thiết kế lỗi API

Hãy chọn status và error code phù hợp cho các tình huống: sai Content-Type, UTF-8 lỗi, thiếu trường, chưa đăng nhập, không có quyền, payload quá lớn, DB tạm ngừng.

### Bài 9 — Validation của tệp

Một CSV có trường `score` bằng `"0"`, `""`, `"101"`, `"90"`, `"abc"`. Theo miền điểm 0–100, hãy phân loại giá trị hợp lệ và không hợp lệ. Trường `" 90 "` có nên hợp lệ không? Hãy ghi rõ lựa chọn của bạn.

### Bài 10 — SQL injection

Tại sao nối `lesson_id` vào chuỗi SQL có rủi ro? Hãy viết lại bằng tham số hóa của một driver bạn biết. Có thể thay parameterized query bằng một regex kiểm tra ID hay không?

### Bài 11 — Thứ tự nhận và idempotency

Client gửi lại cùng `attempt_key` vì lần đầu timeout. Hãy mô tả vì sao chỉ có `UNIQUE` chưa đủ cho trải nghiệm idempotency hoàn chỉnh, nhất là khi payload lần hai khác lần đầu.

### Bài 12 — Kiểm thử parser

Mở rộng kiểm thử `parse_submit_body` với các trường hợp: answer quá dài, null, JSON khóa trùng, body 8.193 byte, `learner_id` do client gửi và `attempt_key` sai ký tự.

### Bài 13 — Ranh giới đầu ra

Đối tượng nội bộ chứa `answer`, `learner_id`, ghi chú người chấm và thông tin truy vết. Thiết kế response DTO cho màn hình xác nhận nộp bài sao cho chỉ trả **trường cần thiết**. Nêu cách kiểm tra không lộ trường nhạy cảm.

### Bài 14 — Giới hạn tài nguyên

Một API phải nhận bảng JSON gồm tối đa 10.000 dòng. Hãy đề xuất giới hạn: byte, độ sâu JSON, số dòng, độ dài trường, timeout và bộ nhớ. Có cần hỗ trợ xử lý theo luồng không? Vì sao?

### Bài 15 — Hợp đồng và bất biến

Viết **tiền điều kiện** và **hậu điều kiện** cho thao tác tạo bài nộp: từ người học đã xác thực và payload đã validate, tới bản ghi đã lưu hoặc lỗi. Nếu ghi DB thành công nhưng phát sự kiện thất bại, điều kiện nào của hệ thống có thể bị vi phạm?

### Bài 16 — Tự tìm phản ví dụ

Một bạn lập trình nói: “Em đã dùng `json.loads`, `try/except` và `strip()` nên input không còn rủi ro.” Hãy đưa ra tối thiểu **năm phản ví dụ** liên quan sai kiểu, dữ liệu quá lớn, quyền truy cập, Unicode, thời gian, SQL, thông điệp gửi lặp hoặc dữ liệu nội bộ bị lộ.

## 26. Checklist trước khi đưa một ranh giới vào vận hành

1. **Đầu vào đến từ đâu?** Hàm, người dùng, tệp, mạng, DB, biến môi trường hay message broker?
2. **Dữ liệu đang ở dạng gì?** Byte, chuỗi, JSON object, CSV row hay đối tượng nội bộ?
3. **Có hợp đồng rõ chưa?** Tên trường, kiểu, giới hạn, trường bắt buộc/tùy chọn, cách hiểu `null`?
4. **Bảng mã và định dạng nào?** UTF-8, thời gian có múi giờ, đơn vị số/tiền?
5. **Đã giới hạn tài nguyên sớm?** Kích thước byte, độ dài trường, số phần tử, độ sâu, timeout?
6. **Có từ chối cú pháp/kiểu/giá trị sai rõ ràng?** Không ép kiểu âm thầm ngoài hợp đồng?
7. **Đã tách validation khỏi xác thực và phân quyền?**
8. **Đối tượng nội bộ có bất biến nào?** Chỉ tạo sau khi kiểm tra thành công?
9. **Đã dùng cơ chế an toàn theo nơi sử dụng?** SQL tham số hóa, HTML escaping, shell arguments, path handling?
10. **Lỗi client và lỗi máy chủ có phân biệt?** Status/error code ổn định, không lộ thông tin?
11. **Đầu ra có DTO riêng?** Không serialize toàn bộ đối tượng nội bộ hoặc bí mật?
12. **Có ràng buộc lưu trữ và giao dịch?** Chống race, trùng ID, rollback, xử lý retry?
13. **Đã kiểm thử input biên và dữ liệu xấu?** Rỗng, null, 0, False, UTF-8 lỗi, JSON sai, khóa trùng?
14. **Đã thử phản hồi và tác động?** Không báo thành công khi lưu thất bại; không lưu dữ liệu bị từ chối?
15. **Đã xem xét vận hành thực?** Log an toàn, metric, I/O, mạng, giới hạn CPU/RAM và khả năng nâng cấp schema?

## Ghi nhớ

- **Ranh giới chương trình** là nơi dữ liệu đi vào hoặc ra khỏi phạm vi có hợp đồng và giả định tin cậy khác nhau. Đầu vào không chỉ là `input()`; đầu ra không chỉ là `print()`.
- **Giải mã byte, parse định dạng, kiểm tra schema, kiểm tra miền giá trị, xác thực danh tính và phân quyền** là những công việc riêng biệt.
- **JSON hợp lệ không bảo đảm dữ liệu hợp lệ**; dữ liệu hợp lệ không bảo đảm người gửi có quyền hành động.
- **Trường thiếu, `null`, chuỗi rỗng, số 0 và False** có thể mang những nghĩa khác nhau; tránh kiểm tra mơ hồ bằng `if not value` khi giá trị falsy hợp lệ.
- **Giới hạn byte, độ dài, độ sâu và thời gian xử lý** giúp bảo vệ tài nguyên. Unicode, số tiền và thời điểm cần quy ước biểu diễn rõ ràng.
- **Kiểm tra đầu vào không thay thế SQL parameterization, output encoding, authorization hoặc giao dịch**. Mỗi lớp giải quyết một loại rủi ro.
- **Hợp đồng đầu ra** cần tên trường, kiểu, lỗi ổn định và chỉ những thông tin được phép trả. Không xác nhận thành công trước khi đáp ứng hậu điều kiện.
- **Kiểm thử ranh giới** phải có ca bình thường, ca sai, dữ liệu biên, trường hợp gửi lặp và tác động tới lưu trữ; từ đó mới có cơ sở xây ứng dụng đáng tin cậy.

**Câu hỏi tự kiểm tra:** Nếu một API nhận JSON hoàn toàn đúng cú pháp, tên bài học đúng mẫu và câu trả lời có nội dung, nhưng người gửi không có quyền nộp bài, dữ liệu dài vượt giới hạn và kho lưu trữ đang lỗi, bạn sẽ phân tách những trách nhiệm nào ở ranh giới, xử lý theo thứ tự nào, và cần những điều kiện nào trước khi trả một phản hồi “đã nhận bài thành công”?
