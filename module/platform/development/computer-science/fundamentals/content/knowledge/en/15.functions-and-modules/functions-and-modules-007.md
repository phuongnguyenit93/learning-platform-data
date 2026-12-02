# Tính gắn kết trong mô-đun và mức phụ thuộc giữa các mô-đun

Một nền tảng học tập cần quản lý nội dung bài học, ghi nhận tiến độ, kiểm tra điều kiện đăng ký, gửi thông báo và xuất báo cáo. Ban đầu, tất cả được viết trong một tệp `helpers.py`. Về sau, sửa cách tính tiến độ lại làm hỏng gửi email; thay cơ sở dữ liệu buộc sửa hàng chục hàm nghiệp vụ; kiểm thử một quy tắc đơn giản phải khởi động cả hệ thống.

Vấn đề không chỉ là **mã quá dài**. Vấn đề là các trách nhiệm bị trộn với nhau và các phần của chương trình biết quá nhiều về chi tiết bên trong của nhau. Hai khái niệm giúp nhìn rõ tình trạng này là:

- **Tính gắn kết (cohesion):** những chức năng và dữ liệu **bên trong cùng một mô-đun** có phục vụ một trách nhiệm có ý nghĩa và liên quan chặt chẽ không?
- **Mức phụ thuộc (coupling):** một mô-đun cần biết và lệ thuộc vào **những mô-đun khác** ở mức nào để thực hiện công việc?

Mục tiêu thiết kế thường là **gắn kết cao, phụ thuộc được kiểm soát**. Tuy nhiên, đây không phải khẩu hiệu “mỗi hàm một tệp” hay “mọi mô-đun phải độc lập hoàn toàn”. Một thiết kế tốt cần **đủ liên kết để phối hợp thực hiện nghiệp vụ**, nhưng những liên kết đó phải **rõ ràng, có chủ đích, dễ thay thế và dễ kiểm thử**.

Bài này thuộc chương **Hàm và mô-đun** của mô-đun **COMPUTER_SCIENCE_FUNDAMENTALS**. Ta sẽ dùng Python để giải thích từ mô hình hàm, dữ liệu và import đến ranh giới nghiệp vụ, kiểm thử, đồ thị phụ thuộc, cơ sở dữ liệu và giao tiếp mạng. Trọng tâm là **cách suy luận về cấu trúc chương trình**, không chỉ cách đặt tên tệp.

## 1. Mô-đun là gì và ranh giới của nó nằm ở đâu?

Trong Python, **module** thường là một tệp `.py` chứa hàm, lớp, hằng số và câu lệnh. **Package** là một cách tổ chức nhiều module dưới một không gian tên. Trong thiết kế phần mềm rộng hơn, “mô-đun” là **đơn vị đóng gói trách nhiệm và giao diện**, có thể là tệp, package, thư viện hoặc thành phần của một hệ thống lớn.

Ví dụ:

~~~text
learning_platform/
    courses/
        __init__.py
        catalog.py
        enrollment_policy.py
    progress/
        __init__.py
        tracking.py
    notifications/
        __init__.py
        email_sender.py
    infrastructure/
        database.py
~~~

Một cách hiểu trách nhiệm:

| Mô-đun | Điều người dùng mong nó làm | Điều không nên mặc định thuộc nó |
| --- | --- | --- |
| `courses.catalog` | Truy xuất, mô tả khóa học và trạng thái có liên quan | Gửi email marketing |
| `courses.enrollment_policy` | Quyết định điều kiện đăng ký theo dữ kiện đã có | Mở kết nối CSDL hoặc định dạng HTML |
| `progress.tracking` | Diễn giải sự kiện hoàn thành và tiến độ | Gửi yêu cầu HTTP tới cổng thanh toán |
| `notifications.email_sender` | Chuyển thông điệp thành việc gửi email qua nhà cung cấp | Tính điểm kết thúc khóa học |
| `infrastructure.database` | Tổ chức truy cập lưu trữ theo hợp đồng kỹ thuật | Tự quyết định người học có đủ tiên quyết hay không |

Đây chỉ là **một phương án chia**, không phải danh mục bắt buộc. Ranh giới thực tế phụ thuộc miền nghiệp vụ, khối lượng mã, đội ngũ, tần suất thay đổi và yêu cầu giao tiếp.

### 1.1. Hàm, lớp, mô-đun và dịch vụ không phải một khái niệm

Một hàm thường cung cấp **một thao tác**; một lớp tổ chức trạng thái và hành vi của **một kiểu đối tượng**; một mô-đun nhóm các phần có trách nhiệm liên quan; còn một dịch vụ triển khai riêng có thể bao gồm **nhiều mô-đun** và giao tiếp với dịch vụ khác qua mạng.

Các nguyên tắc gắn kết và phụ thuộc áp dụng ở **nhiều cấp độ**, nhưng chi phí thay đổi khác nhau. Một lời gọi hàm nội bộ rẻ hơn và dễ refactor hơn nhiều so với một API mạng công khai mà các ứng dụng khác đang phụ thuộc.

### 1.2. Tên tệp không tạo ra ranh giới tốt

Chuyển mọi hàm từ một tệp lớn sang 20 tệp nhỏ chưa chắc tăng gắn kết. Nếu các tệp nhỏ liên tục truy cập biến toàn cục, gọi chéo mọi phía và phải sửa cùng nhau, ta chỉ **phân tán một mô-đun rối** thành nhiều chỗ.

Ranh giới hữu ích phải thể hiện:

1. **Trách nhiệm có thể mô tả rõ**.
2. **Dữ liệu hoặc bất biến mà mô-đun sở hữu**.
3. **Giao diện công khai tối thiểu, ổn định tương đối**.
4. **Những chi tiết được phép thay đổi mà bên ngoài không cần biết**.

## 2. Tính gắn kết: vì sao các thành phần được đặt chung?

**Cohesion** nói về mức độ liên quan giữa các chức năng **bên trong** một đơn vị. Đối với một mô-đun, hãy hỏi:

> “Nếu bỏ tên mô-đun đi, các hàm này có cùng phục vụ một khái niệm hoặc một trách nhiệm rõ ràng không?”

Xét:

~~~python
# misc_helpers.py — ví dụ thiếu gắn kết

def calculate_final_grade(scores):
    ...

def send_marketing_email(recipient, text):
    ...

def format_currency(amount):
    ...

def connect_to_database(settings):
    ...

def verify_access_token(token):
    ...
~~~

Các hàm đều có thể “hữu ích”, nhưng **tính hữu ích** không phải một trách nhiệm chung. Chúng thay đổi vì những lý do khác nhau: quy tắc chấm điểm, nhà cung cấp email, đơn vị tiền, driver CSDL và chính sách xác thực.

Một cấu trúc rõ hơn:

~~~text
grading/
    policies.py           # Quy tắc tính và phân loại điểm
notifications/
    email_gateway.py      # Giao tiếp nhà cung cấp gửi email
finance/
    money_formatting.py   # Định dạng giá trị tiền theo hợp đồng
infrastructure/
    database.py           # Kết nối và truy cập dữ liệu
identity/
    token_verification.py # Xác minh thông tin xác thực
~~~

**Cùng lý do thay đổi** là một phép thử thực dụng. Nếu có một thay đổi nghiệp vụ về cách tính điểm, ta muốn phần lớn sửa đổi nằm trong **khu vực chấm điểm**, không khiến người bảo trì phải sửa module email hay CSDL.

### 2.1. “Một trách nhiệm” không phải “chỉ một hàm”

Một mô-đun chấm điểm có thể chứa nhiều hàm:

- `validate_scores`.
- `weighted_average`.
- `classify_grade`.
- `final_result`.

Chúng gắn kết khi cùng thực hiện **chính sách đánh giá kết quả học tập** và cùng phụ thuộc vào những quy tắc được xác định rõ.

Ngược lại, một hàm dài có thể thiếu gắn kết nếu nó đồng thời **đọc CSDL, tính điểm, ghi hóa đơn, gửi email và định dạng báo cáo**. Số hàm và số dòng **không trực tiếp đo được** tính gắn kết.

### 2.2. Bất biến và dữ liệu cũng tạo gắn kết

Ví dụ một mô-đun `progress` quản lý sự thật “mỗi bài học đã hoàn thành chỉ được tính một lần”. Các thao tác thêm bài hoàn thành, tính tổng và tính tỷ lệ cùng dựa vào **bất biến đó**. Việc giữ chúng ở cùng một ranh giới có thể hữu ích hơn tách thành các mô-đun `add`, `count` và `percentage` chỉ vì tên động từ khác nhau.

## 3. Những mức gắn kết thường được nhắc đến

Một số tài liệu thiết kế phần mềm giới thiệu những **dạng gắn kết** từ yếu đến mạnh. Đây là **khung phân tích kinh điển**, không phải thang đo tuyệt đối áp dụng chính xác cho mọi kiến trúc.

| Dạng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Coincidental** — ngẫu nhiên | Các thao tác được gom vì tiện, không có mục đích rõ | `utils.py` chứa chấm điểm, email, token, SQL |
| **Logical** — cùng loại kỹ thuật | Các thao tác thuộc một nhóm chung nhưng phục vụ yêu cầu khác nhau | Một dispatcher “làm mọi kiểu xuất dữ liệu” dựa vào cờ |
| **Temporal** — cùng thời điểm | Các thao tác thường chạy cùng một giai đoạn | Một hàm khởi động khởi tạo log, đọc config, kết nối CSDL |
| **Procedural** — cùng quy trình | Các thao tác liên tiếp theo một trình tự nhưng dữ liệu và trách nhiệm ít liên hệ | Một tệp chỉ tập hợp bước A, B, C của một kịch bản |
| **Communicational** — cùng dữ liệu | Các thao tác cùng xử lý một tập dữ liệu | Một module xem và cập nhật hồ sơ khóa học |
| **Sequential** — đầu ra bước trước là đầu vào bước sau | Các thao tác hợp thành đường xử lý dữ liệu có quan hệ mạnh hơn | Parse dữ liệu, chuẩn hóa, phân tích cấu trúc |
| **Functional** — một chức năng rõ | Các phần cùng thực hiện một mục tiêu được định nghĩa chặt | Xác định kết quả đánh giá từ điểm hợp lệ |

Không nhất thiết một mô-đun “temporal cohesion” luôn phải tách. Một **composition root** dùng để lắp ghép các thành phần khi khởi động có chủ đích tập hợp nhiều thao tác cấu hình **cùng thời điểm**. Điều cần xem là nó có **chiếm luôn trách nhiệm nghiệp vụ** hay chỉ điều phối khởi tạo.

### 3.1. Nhận diện gắn kết thấp qua lý do thay đổi

Hãy hỏi một câu cụ thể: “Khi quy tắc xác nhận hoàn thành bài học thay đổi, những hàm nào cần chỉnh?”

- Nếu sửa trong `progress` và bài kiểm thử của nó, ranh giới có vẻ hợp lý.
- Nếu phải tìm trong `email_utils`, `common.py` và `database_helpers`, logic tiến độ có thể đang bị phân tán.
- Nếu sửa `progress` lại bắt buộc cập nhật `payment` không liên quan, có thể ranh giới và quan hệ phụ thuộc đang sai.

### 3.2. Dùng tên mô-đun như một bài kiểm tra

Tên rõ thường là danh từ hoặc khái niệm nghiệp vụ: `enrollment`, `grading`, `course_catalog`, `report_export`.

Tên như `misc`, `helpers`, `global_utils`, `common_stuff` không tự động sai, nhưng thường là tín hiệu nên hỏi **những phần trong đó thực sự cùng lý do thay đổi không**.

## 4. Ví dụ: chuyển từ mô-đun nhiều việc sang mô-đun gắn kết

Giả sử mã ban đầu:

~~~python
def process_course_action(course_id, learner_id, action, db, mail):
    course = db.fetch_course(course_id)
    if action == "enroll":
        if course["remaining_seats"] <= 0:
            return "FULL"
        db.create_enrollment(course_id, learner_id)
        mail.send(learner_id, "Đăng ký thành công")
        return "OK"
    if action == "grade":
        scores = db.fetch_scores(learner_id, course_id)
        return sum(scores) / len(scores)
    if action == "publish":
        db.set_course_status(course_id, "published")
        return "OK"
    raise ValueError("Unsupported action")
~~~

Đoạn mã có nhiều vấn đề:

1. Một hàm xử lý **đăng ký, chấm điểm và phát hành**, là các lý do thay đổi khác nhau.
2. Đầu vào `action` điều khiển những nhánh nghiệp vụ gần như không liên quan.
3. Hàm biết chi tiết `db.fetch_course`, `db.create_enrollment`, `mail.send`.
4. Thao tác tạo đăng ký và gửi email có các **ranh giới thất bại khác nhau**.
5. Phép tính trung bình trên `scores=[]` sẽ chia cho 0.
6. “Còn chỗ” được kiểm tra trên dữ liệu đọc trước, nên cần thêm **bảo đảm đồng thời khi ghi**.

Giải pháp không đơn giản là tách ba nhánh thành ba hàm trong cùng tệp. Cần phân biệt:

~~~text
enrollment/
    policy.py             # Quyết định đủ điều kiện
    service.py            # Điều phối một lần đăng ký

grading/
    policy.py             # Quy tắc tính điểm, kết quả học tập

publishing/
    workflow.py           # Trạng thái và quy tắc phát hành

notifications/
    sender.py             # Gửi thông báo qua một gateway

infrastructure/
    repositories.py       # Thao tác lưu trữ
~~~

Tầng điều phối vẫn có thể gọi các mô-đun khác, nhưng trách nhiệm của nó là **điều phối một ca sử dụng cụ thể**, không sở hữu mọi quy tắc.

### 4.1. Chia theo “danh từ nghiệp vụ” chưa chắc đủ

Một mô-đun `course` quá lớn có thể vẫn chứa mọi thứ vì “tất cả đều liên quan khóa học”. Khi số chức năng tăng, có thể cần chia thành **catalog**, **enrollment**, **publishing**, **progress** theo những **khả năng nghiệp vụ** thay đổi tương đối độc lập.

Ngược lại, quá sớm tạo một package cho mỗi động từ có thể khiến logic đơn giản bị xé vụn. **Ranh giới nên phản ánh trách nhiệm và lịch sử thay đổi**, không phải số lượng danh từ.

## 5. Mức phụ thuộc: một mô-đun cần biết gì về mô-đun khác?

**Coupling** mô tả quan hệ phụ thuộc giữa các thành phần. Nếu mô-đun A gọi B, import một kiểu từ B hoặc phụ thuộc định dạng dữ liệu do B định nghĩa, A có một dạng phụ thuộc vào B.

~~~text
Enrollment Service
        |
        | gọi để đọc khóa học
        v
Course Repository
        |
        | dùng SQL
        v
Database Driver
~~~

Vấn đề không phải sự tồn tại của mũi tên. Vấn đề là **mũi tên có ý nghĩa gì**:

- A chỉ biết **giao diện ổn định** của B?
- A phải biết B lưu dữ liệu ở bảng nào?
- A có quyền sửa trực tiếp biến nội bộ của B?
- Thay một chi tiết nhỏ trong B có buộc A sửa theo?
- A có thể được kiểm thử bằng một B thay thế phù hợp không?

### 5.1. Coupling là đặc tính của quan hệ, không chỉ số lượng import

Hai mô-đun có một import vẫn có thể phụ thuộc chặt nếu A trực tiếp thao tác **trạng thái nội bộ không ổn định** của B.

Ngược lại, một mô-đun có nhiều phụ thuộc vào các **giao diện nhỏ, rõ, ổn định** vẫn có thể bảo trì tốt. Đếm import chỉ là tín hiệu ban đầu, **không đủ xác định độ chặt của phụ thuộc**.

### 5.2. Phụ thuộc có hướng

Nếu A import B:

~~~text
A ------> B
~~~

thì A **phụ thuộc vào** B. Nếu giao diện mà A dùng thay đổi không tương thích, A có thể phải sửa. Không có nghĩa B cũng phụ thuộc A.

Nhận thức hướng phụ thuộc quan trọng khi thiết kế kiến trúc: các thành phần nghiệp vụ ổn định thường nên **ít biết chi tiết kỹ thuật dễ thay đổi**, như driver CSDL hoặc thư viện HTTP cụ thể.

## 6. Những dạng coupling thường gặp

Các tên sau xuất hiện trong nhiều tài liệu về thiết kế cấu trúc; chúng giúp nhận diện **nguồn thay đổi lan truyền**, không nên coi là bảng xếp hạng tuyệt đối trong mọi trường hợp.

| Dạng phụ thuộc | Mô tả | Ví dụ | Nguy cơ |
| --- | --- | --- | --- |
| **Content coupling** | Một mô-đun biết/sửa trực tiếp chi tiết nội bộ của mô-đun khác | Chạm vào cấu trúc dữ liệu “private” của module B | Thay cấu trúc B làm A hỏng |
| **Common coupling** | Nhiều mô-đun cùng dùng và sửa trạng thái toàn cục | `global_settings` bị cập nhật từ nhiều nơi | Khó biết ai thay đổi trạng thái |
| **External coupling** | Cùng phụ thuộc giao thức/định dạng/thiết bị bên ngoài | Hai module cùng hiểu một layout tệp cố định | Đổi chuẩn ngoài buộc sửa nhiều nơi |
| **Control coupling** | A điều khiển hành vi nội bộ B bằng cờ/chế độ | `process(data, mode="send_or_grade")` | B chứa nhiều đường đi khác trách nhiệm |
| **Stamp coupling** | Truyền cấu trúc lớn dù bên nhận chỉ cần phần nhỏ | Truyền toàn bộ `UserProfile` chỉ để lấy `user_id` | Phụ thuộc vào nhiều trường không cần |
| **Data coupling** | Giao tiếp qua dữ liệu cần thiết, rõ nghĩa | `calculate_grade(scores, weights)` | Thường dễ hiểu nếu hợp đồng ổn định |
| **Message / interface coupling** | Thành phần tương tác qua hợp đồng trừu tượng rõ | `CourseReader.get(course_id)` | Giảm phụ thuộc vào cách triển khai cụ thể |

**Đặc biệt:** `external coupling` không phải lúc nào tránh được. Nếu cả hai hệ thống phải tuân thủ một chuẩn dữ liệu bên ngoài, quan trọng là **đóng gói việc đọc/ghi chuẩn trong một adapter** thay vì để chi tiết định dạng rải khắp miền nghiệp vụ.

### 6.1. Coupling kiểu control qua cờ

~~~python
def process_record(record, should_send_email, should_update_score):
    if should_update_score:
        update_score(record)
    if should_send_email:
        send_email(record)
~~~

Một hàm như vậy bắt người gọi biết **hai cơ chế khác nhau** và các tổ hợp cờ có thể hợp lệ hay không. Nếu đây là một ca sử dụng cụ thể, tốt hơn có thể là:

~~~python
def update_score(record):
    ...

def send_email(record):
    ...
~~~

và một hàm điều phối gọi theo **quy trình đã đặc tả**. Tuy nhiên, một tham số Boolean như `include_archived=False` không tự động là thiết kế xấu; nó có thể là một lựa chọn lọc dữ liệu hợp lý. Hãy đánh giá **cờ có làm hàm nhận nhiều trách nhiệm hay chỉ là tham số của cùng một trách nhiệm**.

### 6.2. Coupling kiểu stamp

~~~python
def make_lesson_url(user_profile, lesson_id):
    return f"/learners/{user_profile['id']}/lessons/{lesson_id}"
~~~

Nếu hàm chỉ cần ID, có thể viết:

~~~python
def make_lesson_url(learner_id: str, lesson_id: str) -> str:
    return f"/learners/{learner_id}/lessons/{lesson_id}"
~~~

Hàm thứ hai ít biết hơn về cấu trúc hồ sơ người dùng. Nhưng **không phải lúc nào truyền object cũng là stamp coupling xấu**: nếu hàm cần một thực thể đầy đủ để duy trì bất biến nghiệp vụ, dùng kiểu `Course` rõ nghĩa có thể tốt hơn truyền 12 trường riêng lẻ.

### 6.3. Coupling vào trạng thái toàn cục

~~~python
# global_state.py
CURRENT_TENANT = "tenant-a"
~~~

Nếu hàng chục hàm âm thầm đọc `CURRENT_TENANT`, việc xử lý đồng thời hai tenant dễ sai và kiểm thử phải sửa trạng thái chung. Truyền `tenant_id` hoặc một **request context** được quản lý đúng phạm vi thường làm phụ thuộc rõ hơn.

Không phải mọi hằng số toàn cục đều có hại. Một bảng hằng **bất biến** về mã lỗi hoặc ngưỡng giao thức có thể là phụ thuộc hợp lý; rủi ro lớn nằm ở **trạng thái có thể thay đổi không có chủ sở hữu rõ**.

## 7. Gắn kết và coupling là hai trục đánh giá khác nhau

Không nên coi “cao cohesion” và “thấp coupling” là hai cách gọi của cùng một điều.

| | Coupling được kiểm soát | Coupling chặt |
| --- | --- | --- |
| **Cohesion cao** | Mô-đun chuyên trách, tương tác qua hợp đồng rõ | Mô-đun làm đúng một việc nhưng biết chi tiết nội bộ của nhiều nơi |
| **Cohesion thấp** | Nhiều việc không liên quan được gom vào một interface “dùng chung” | “God module” vừa ôm nhiều việc vừa bị mọi nơi truy cập nội bộ |

Ví dụ, `grading` có thể rất gắn kết vì chỉ tính điểm, nhưng nếu nó đọc trực tiếp 12 bảng SQL và gọi API của ba dịch vụ để lấy dữ liệu, coupling vẫn cao. Ngược lại, một `generic_utils` không có trách nhiệm rõ nhưng dùng toàn hàm thuần có thể có coupling thấp mà cohesion vẫn yếu.

### 7.1. “Giảm phụ thuộc” không phải “xóa hết phụ thuộc”

Một service đăng ký **cần** biết có khóa học và người học. Nếu thay bằng các mô-đun hoàn toàn không giao tiếp, ta không thể thực hiện quy trình đăng ký. Mục tiêu là **giới hạn điều mà mỗi mô-đun cần biết**, và cho phép thay đổi nội bộ mà không phá hợp đồng.

### 7.2. Tối ưu hai trục có thể tạo đánh đổi

Để giữ các quy tắc liên quan ở một nơi, ta có thể tạo một mô-đun nghiệp vụ tương đối lớn, đổi lại số lời gọi qua ranh giới ít hơn. Nếu tách quá mịn chỉ để giảm số dòng trong mỗi tệp, số tương tác và chỗ điều phối tăng lên.

Thiết kế tốt dựa trên **chi phí thay đổi và tính đúng**, không phải đếm số mô-đun.

## 8. Interface công khai và che giấu thông tin

**Information hiding** nghĩa là mô-đun công bố **những gì bên ngoài cần dùng**, đồng thời giữ chi tiết bên trong có thể thay đổi độc lập.

~~~text
Người gọi
    |
    | find_course(course_id)
    v
+---------------------------+
|       CourseCatalog       |
| Giao diện công khai       |
|                           |
| Nội bộ có thể dùng:       |
| - dict trong RAM          |
| - SQL                     |
| - HTTP                    |
| - cache                   |
+---------------------------+
~~~

Người gọi cần biết **giao diện tra cứu**, không cần biết tên bảng SQL hay cách kết nối. Nhờ vậy, đổi công nghệ lưu trữ **có khả năng** không yêu cầu đổi mã người gọi, miễn hợp đồng được giữ nguyên.

### 8.1. Ví dụ Python: đưa chi tiết vào một adapter

~~~python
# bad_caller.py — phụ thuộc trực tiếp vào schema CSDL
def course_title(connection, course_id):
    row = connection.execute(
        "SELECT title FROM courses WHERE course_id = ?",
        (course_id,)
    ).fetchone()
    return None if row is None else row[0]
~~~

Nếu nhiều module đều viết SQL và biết tên cột `title`, thay schema có thể buộc sửa rất rộng. Một adapter:

~~~python
# course_repository.py — ví dụ dùng SQLite-like DB-API
def find_title(connection, course_id: str) -> str | None:
    row = connection.execute(
        "SELECT title FROM courses WHERE course_id = ?",
        (course_id,)
    ).fetchone()
    return None if row is None else row[0]
~~~

Tầng gọi chỉ dùng:

~~~python
title = find_title(connection, "CS-101")
~~~

Đây mới là bước **gom chi tiết SQL vào một nơi**. Coupling vẫn còn vì người gọi phải truyền `connection`. Nếu muốn tách sâu hơn, có thể tạo `CourseRepository` có interface riêng và tiêm dependency thay vì để service biết cả kết nối.

### 8.2. Encapsulation không phải cơ chế an ninh

Quy ước tên `_internal` trong Python giúp cảnh báo “không phải API công khai”, nhưng không ngăn mọi mã truy cập. Che giấu chi tiết nhằm **kiểm soát phụ thuộc và thay đổi**, không thay thế kiểm tra quyền, giới hạn truy cập dữ liệu hoặc cơ chế bảo mật.

## 9. Dependency inversion: phụ thuộc vào hợp đồng, không vào chi tiết

Một ứng dụng thường có các phần:

~~~text
Nghiệp vụ đăng ký
         |
         v
Truy vấn / ghi cơ sở dữ liệu
         |
         v
Driver PostgreSQL / SQLite / ...
~~~

Nếu tầng nghiệp vụ import trực tiếp một driver và gọi SQL ở khắp nơi, ta khó thay thế cách lưu trữ và khó kiểm thử độc lập.

**Đảo ngược phụ thuộc (Dependency Inversion Principle, DIP)** hướng đến việc các chính sách cấp cao **không phụ thuộc trực tiếp vào chi tiết cấp thấp**, mà cả hai dựa vào **một trừu tượng phù hợp**.

### 9.1. Định nghĩa hợp đồng bằng Python `Protocol`

~~~python
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Course:
    course_id: str
    title: str
    is_open: bool


class CourseReader(Protocol):
    def get(self, course_id: str) -> Course | None:
        ...


def display_course_title(
    course_id: str,
    reader: CourseReader,
) -> str:
    course = reader.get(course_id)
    if course is None:
        return "Không tìm thấy khóa học"
    return course.title
~~~

Hàm `display_course_title` biết **CourseReader.get` trả `Course | None`, không biết dữ liệu lấy từ SQL, HTTP hay RAM.

### 9.2. Adapter bộ nhớ dành cho ví dụ hoặc kiểm thử

~~~python
class InMemoryCourseReader:
    def __init__(self, courses: list[Course]):
        self._by_id = {
            course.course_id: course for course in courses
        }

    def get(self, course_id: str) -> Course | None:
        return self._by_id.get(course_id)


catalog = InMemoryCourseReader([
    Course("CS-101", "Nhập môn thuật toán", True),
])

assert display_course_title("CS-101", catalog) == "Nhập môn thuật toán"
assert display_course_title("CS-999", catalog) == "Không tìm thấy khóa học"
~~~

`InMemoryCourseReader` thỏa hình dạng yêu cầu của `CourseReader` mà không cần kế thừa chính thức. `Protocol` hỗ trợ **kiểm tra kiểu cấu trúc qua công cụ phân tích kiểu**; nó không tự xác thực toàn bộ hợp đồng nghiệp vụ tại runtime.

### 9.3. Đường phụ thuộc sau khi tách

~~~text
             +---------------------+
             | CourseReader        |
             | (contract / port)   |
             +---------------------+
                ^               ^
       uses     |               | implements
                |               |
       CourseService       SqlCourseReader
                                  |
                                  v
                             DB Driver
~~~

Trong mô hình này, chính sách nghiệp vụ không cần import `SqlCourseReader`. Chương trình ở **điểm lắp ghép (composition root)** sẽ chọn adapter cụ thể.

### 9.4. Không tạo interface chỉ để trang trí

Nếu một chương trình nhỏ chắc chắn chỉ có một cách đọc dữ liệu, việc tạo mười interface cho mười hàm có thể làm mã khó theo dõi hơn. Trừu tượng có giá trị khi nó:

- Giữ ổn định một **ranh giới có lý do thay đổi khác nhau**.
- Cho phép kiểm thử thay thế dependency đắt hoặc không ổn định.
- Làm rõ hợp đồng giữa nghiệp vụ và hạ tầng.
- Hỗ trợ nhiều cách triển khai thực sự hoặc thay đổi có khả năng cao.

**Không phải mọi import đều cần một interface riêng.**

## 10. Dependency injection và việc lắp ghép các mô-đun

**Dependency injection (DI)** nghĩa là một thành phần nhận dependency từ bên ngoài, thay vì tự âm thầm tạo mọi dependency bên trong.

### 10.1. Tạo phụ thuộc bên trong: khó thay thế

~~~python
class CourseServiceTightlyCoupled:
    def __init__(self):
        self.reader = RealSqlCourseReader()
~~~

Đây là ví dụ sơ đồ; `RealSqlCourseReader` được giả định tồn tại. Lớp này tự chọn công nghệ lưu trữ, nên muốn kiểm thử quy tắc nghiệp vụ có thể phải mở kết nối thật hoặc monkey-patch nhiều thứ.

### 10.2. Nhận phụ thuộc từ bên ngoài

~~~python
class CourseService:
    def __init__(self, reader: CourseReader):
        self._reader = reader

    def title_of(self, course_id: str) -> str | None:
        course = self._reader.get(course_id)
        return None if course is None else course.title


service = CourseService(catalog)
assert service.title_of("CS-101") == "Nhập môn thuật toán"
~~~

Service chỉ biết giao diện, adapter được cung cấp từ ngoài. Đây là **constructor injection**; có thể dùng truyền qua tham số hàm hoặc cấu hình phù hợp trong những trường hợp khác.

### 10.3. Composition root

~~~python
# main.py — sơ đồ ý tưởng
reader = SqlCourseReader(db_connection)
service = CourseService(reader)
controller = CourseController(service)
~~~

Các tên `SqlCourseReader` và `CourseController` là **thành phần minh họa**, không phải đã định nghĩa ở ví dụ trước.

Điểm khởi động được phép biết chi tiết **lắp ghép**; không nhất thiết mỗi service nghiệp vụ đều phải tự nhận biết SQL, HTTP hay nhà cung cấp email. Một composition root có thể dùng container DI, nhưng **không cần framework** để áp dụng nguyên tắc.

### 10.4. DI không tự bảo đảm coupling thấp

Nếu service nhận một đối tượng `EverythingManager` với 100 phương thức và gọi sâu vào trạng thái nội bộ của nó, vẫn có coupling cao, dù dependency được truyền qua constructor.

Điều quyết định là **hợp đồng nhận vào nhỏ và phù hợp trách nhiệm**, không chỉ kỹ thuật truyền đối tượng.

## 11. Interface segregation: chỉ yêu cầu khả năng cần thiết

Xét interface:

~~~python
class GiantRepository(Protocol):
    def get_course(self, course_id): ...
    def save_course(self, course): ...
    def delete_course(self, course_id): ...
    def send_email(self, recipient, body): ...
    def export_pdf(self, report): ...
    def charge_payment(self, amount): ...
~~~

Hàm chỉ cần đọc tên khóa học mà phụ thuộc vào toàn bộ interface như vậy sẽ bị buộc hiểu một hợp đồng có quá nhiều trách nhiệm.

Một hợp đồng hẹp:

~~~python
class CourseTitleReader(Protocol):
    def get_title(self, course_id: str) -> str | None:
        ...


def course_heading(
    reader: CourseTitleReader,
    course_id: str,
) -> str:
    title = reader.get_title(course_id)
    if title is None:
        return "Khóa học không tồn tại"
    return f"Khóa học: {title}"
~~~

Hàm này phụ thuộc **đúng một khả năng**. Những phụ thuộc không cần thiết không xuất hiện trong hợp đồng.

### 11.1. Hẹp không đồng nghĩa phải có một phương thức

Một interface cho việc đăng ký có thể hợp lý khi chứa các thao tác liên quan chặt như `reserve_seat` và `confirm_enrollment`, nếu chúng được thiết kế trong một giao dịch nghiệp vụ có hợp đồng rõ.

Điều cần tránh là buộc mọi người dùng của một interface **biết hoặc cài những phần không liên quan**.

### 11.2. Tránh interface “rỗng nghĩa”

Tên `IManager` với phương thức `execute(data)` không nói rõ dữ liệu nào, hậu điều kiện nào hoặc lỗi nào. Nó có thể che công nghệ nhưng **không che được sự mơ hồ**.

Trừu tượng tốt nên nêu **ngôn ngữ miền nghiệp vụ**: `CourseReader`, `EnrollmentWriter`, `ProgressRecorder`.

## 12. Dữ liệu dùng chung, quyền sở hữu và bất biến

Một mô-đun gắn kết không chỉ sở hữu hàm; nó còn có thể sở hữu **quy tắc hợp lệ của một tập dữ liệu**.

Ví dụ `progress` bảo đảm:

> Một bài học được tính hoàn thành tối đa một lần cho mỗi người học, và tỷ lệ hoàn thành bằng số bài đã hoàn thành chia cho tổng số bài hợp lệ.

Nếu module khác tự sửa cấu trúc dữ liệu `completed_lesson_ids`, bất biến có thể bị phá.

### 12.1. Ví dụ đóng gói một quy tắc

~~~python
class Progress:
    def __init__(self, lesson_ids: set[str]):
        self._all_lessons = frozenset(lesson_ids)
        self._completed: set[str] = set()

    def complete(self, lesson_id: str) -> None:
        if lesson_id not in self._all_lessons:
            raise ValueError("Bài học không thuộc khóa")
        self._completed.add(lesson_id)

    def completion_rate(self) -> float:
        if not self._all_lessons:
            return 0.0
        return len(self._completed) / len(self._all_lessons)

    def completed_ids(self) -> frozenset[str]:
        return frozenset(self._completed)


p = Progress({"L1", "L2", "L3"})
p.complete("L1")
p.complete("L1")
assert p.completion_rate() == 1 / 3
assert p.completed_ids() == frozenset({"L1"})
~~~

`Progress` dùng tập hợp nên gọi `complete("L1")` hai lần vẫn chỉ tính một bài. Phương thức `completed_ids` trả **frozenset** để người gọi không thể trực tiếp thêm ID vào tập nội bộ qua giá trị trả.

### 12.2. Cảnh báo về lớp trừu tượng ở Python

Thuộc tính `_completed` vẫn có thể bị truy cập trực tiếp nếu người dùng cố ý. Đóng gói ở đây là **hợp đồng và quy ước sử dụng**, không phải bảo vệ bộ nhớ tuyệt đối.

Trong hệ thống nhiều tiến trình, đối tượng `Progress` trong RAM cũng không tự bảo đảm dữ liệu lưu ở CSDL giữ bất biến. Có thể cần **unique constraint**, giao dịch hoặc cơ chế kiểm soát đồng thời.

### 12.3. Ai được quyền thay đổi dữ liệu?

Một thiết kế hữu ích xác định:

- **Chủ sở hữu của quy tắc**: ví dụ `progress` kiểm soát cách ghi nhận hoàn thành.
- **Người đọc được phép**: ví dụ `reporting` gọi `completion_rate()`.
- **Giao diện cập nhật**: ví dụ `complete(lesson_id)` thay vì sửa trường nội bộ.
- **Ranh giới giao dịch** nếu nhiều nơi cùng truy cập dữ liệu.

Quyền sở hữu rõ làm giảm coupling qua **trạng thái chung** và tập trung những bất biến tại một nơi.

## 13. Dependency graph: hình dung ảnh hưởng của thay đổi

Ta có thể biểu diễn quan hệ import hoặc gọi API thành **đồ thị có hướng**:

\[
G=(V,E),
\]

trong đó mỗi đỉnh \(v\in V\) đại diện cho một mô-đun, và cạnh \(A\to B\) nghĩa là A **phụ thuộc** vào B theo một quan hệ đã xác định.

~~~text
http_controller ------> enrollment_service
                             |
                             +----> enrollment_policy
                             |
                             +----> course_reader_port
                             |
                             +----> enrollment_writer_port

sql_course_reader ------> course_reader_port
sql_enrollment_writer --> enrollment_writer_port
~~~

Đồ thị này giúp hỏi:

- Mô-đun nào có nhiều nơi phụ thuộc?
- Mô-đun nào phụ thuộc rất nhiều chi tiết?
- Nếu một giao diện thay đổi, những thành phần nào có thể bị ảnh hưởng?
- Có **chu trình phụ thuộc** không?

### 13.1. Fan-in và fan-out

Một cách đo thô:

- **Fan-in:** số thành phần **phụ thuộc vào** mô-đun đang xét.
- **Fan-out:** số thành phần mà mô-đun đang xét **phụ thuộc vào**.

Một mô-đun có fan-in cao có thể là **giao diện dùng chung quan trọng**; sửa nó cần thận trọng. Một mô-đun có fan-out cao có thể đang điều phối nhiều khả năng hợp lệ, hoặc có thể đang biết quá nhiều chi tiết — phải xem nội dung.

### 13.2. Afferent và efferent coupling

Trong một số hệ đo kiến trúc:

- \(C_a\): số phụ thuộc **đi vào** một package, còn gọi *afferent coupling*.
- \(C_e\): số phụ thuộc **đi ra** từ package, còn gọi *efferent coupling*.

Một chỉ số tham khảo:

\[
I=\frac{C_e}{C_a+C_e},
\]

khi \(C_a+C_e>0\).

Chỉ số này được gọi là **instability** theo một cách đo phụ thuộc: \(I\) gần 0 nghĩa là nhiều nơi phụ thuộc vào package hơn số package mà nó phụ thuộc; gần 1 nghĩa là ngược lại.

**Không được nhầm chỉ số này với xác suất phần mềm có lỗi**, độ ổn định khi chạy hoặc độ an toàn. Nó chỉ phản ánh **cấu trúc cạnh phụ thuộc** theo cách đo đã chọn, còn phụ thuộc cụ thể mạnh/yếu, trách nhiệm và chất lượng giao diện chưa được thể hiện.

### 13.3. Phụ thuộc nhiều chiều

Trong kiến trúc thực tế, có nhiều loại cạnh:

- Import tại thời điểm chạy.
- Phụ thuộc kiểu khi biên dịch.
- Gọi API mạng.
- Đọc cùng một schema CSDL.
- Phụ thuộc vào một biến môi trường, định dạng tệp hoặc hợp đồng sự kiện.

Một sơ đồ chỉ đếm **import Python** có thể bỏ sót coupling thông qua database, JSON schema hoặc quy ước chung. Đánh giá ranh giới nên nêu rõ **loại phụ thuộc đang quan sát**.

## 14. Chu trình phụ thuộc và import vòng

Đồ thị phụ thuộc có thể có chu trình:

~~~text
module_a ---> module_b
    ^             |
    +-------------+
~~~

Chu trình không tự chứng minh chương trình sai, nhưng thường làm các mô-đun **khó hiểu, khó khởi tạo và khó thay đổi độc lập**.

### 14.1. Ví dụ import vòng ở Python

~~~python
# enrollment.py — ví dụ minh họa nguy cơ
from notifications import send_enrollment_notice

def enroll():
    send_enrollment_notice()

# notifications.py
from enrollment import enroll

def send_enrollment_notice():
    ...
~~~

Trong một số trình tự khởi tạo, việc import các tên chưa được định nghĩa từ mô-đun **đang khởi tạo dở** có thể gây lỗi import vòng. Nhưng không phải mọi import vòng đều luôn thất bại; Python có cơ chế cache module và thời điểm truy cập tên ảnh hưởng kết quả.

### 14.2. Cách gỡ theo trách nhiệm

Hãy hỏi: **vì sao notifications cần gọi enrollment?**

- Nếu chỉ để nhận dữ liệu, có thể truyền một sự kiện hoặc DTO rõ nghĩa.
- Nếu đang điều phối “đăng ký rồi gửi thông báo”, việc điều phối có thể thuộc **application service** thay vì hai module gọi nhau.
- Nếu hai module chia sẻ một hợp đồng, chuyển **kiểu hoặc interface thực sự dùng chung** vào một module phù hợp, không gom tất cả vào `common.py` một cách tùy tiện.

Ví dụ:

~~~text
enrollment_service ---> enrollment_policy
          |
          +------------> notification_port

email_notification_adapter ---> notification_port
~~~

Thay vì `notifications` import ngược `enrollment_service`, service đăng ký điều phối hoặc phát một sự kiện theo hợp đồng.

### 14.3. Không giải quyết kiến trúc chỉ bằng import cục bộ

Đôi khi chuyển `import` vào **bên trong hàm** có thể tránh lỗi khởi tạo tạm thời, nhưng **quan hệ phụ thuộc hai chiều vẫn còn**. Đây có thể là giải pháp kỹ thuật ngắn hạn; nếu các mô-đun thực sự bị ràng buộc chặt, nên xem xét lại ranh giới và trách nhiệm.

## 15. Tổ chức theo tầng, theo khả năng và hướng phụ thuộc

Có nhiều cách nhóm module. Hai hình thức thường gặp:

**Theo tầng kỹ thuật:**

~~~text
controllers/
services/
repositories/
models/
utils/
~~~

**Theo khả năng nghiệp vụ (feature-oriented):**

~~~text
catalog/
enrollment/
progress/
grading/
notifications/
~~~

Không có cách nào luôn đúng. Theo tầng có thể phù hợp khi cấu trúc nhỏ và trách nhiệm kỹ thuật rõ. Theo khả năng giúp các thay đổi cùng nghiệp vụ nằm gần nhau hơn.

### 15.1. Một thiết kế hỗn hợp

~~~text
learning_platform/
    enrollment/
        domain.py         # Policy và bất biến
        service.py        # Ca sử dụng đăng ký
        ports.py          # Các hợp đồng lưu trữ/gửi sự kiện
        adapters/
            sql_store.py

    progress/
        domain.py
        service.py
        ports.py
        adapters/
            sql_store.py

    shared/
        ids.py            # Chỉ những kiểu định danh chung rõ nghĩa
~~~

Mỗi feature chứa các phần liên quan; bên trong vẫn có **phân chia chính sách–giao diện–hạ tầng** nếu thực sự cần.

### 15.2. Nguyên tắc hướng phụ thuộc

Một cách tổ chức thường hữu ích:

~~~text
             Web / CLI / API
                    |
                    v
             Application service
               /         \
              v           v
         Domain rules    Ports
                           ^
                           |
                   Infrastructure adapters
~~~

Tầng nghiệp vụ không cần biết `psycopg`, `requests` hoặc các chi tiết framework. Adapter hiểu cách truy cập CSDL/mạng và thực hiện hợp đồng mà nghiệp vụ yêu cầu.

Tuy nhiên, sơ đồ chỉ là **một lựa chọn kiến trúc**. Với một script nhỏ chỉ xử lý một tệp CSV, mô hình nhiều tầng như trên có thể quá nặng; một vài hàm thuần cùng lớp adapter rõ ràng có thể đủ.

## 16. Ví dụ hoàn chỉnh: ranh giới giữa chính sách và lưu trữ đăng ký

Xét một bài toán nhỏ của nền tảng học tập: người học muốn đăng ký khóa học. Ta muốn:

- Quy tắc đăng ký **dễ kiểm thử**.
- Mã nghiệp vụ không import driver CSDL.
- Việc **kiểm tra và giữ chỗ** phải có hợp đồng riêng để chống đồng thời.

### 16.1. Một chính sách thuần

~~~python
from dataclasses import dataclass
from enum import Enum


class EnrollmentDenial(Enum):
    COURSE_CLOSED = "course_closed"
    PREREQUISITES_MISSING = "prerequisites_missing"
    COURSE_FULL = "course_full"


@dataclass(frozen=True)
class CourseFacts:
    is_open: bool
    required_lessons: frozenset[str]
    remaining_seats: int


def preliminary_decision(
    course: CourseFacts,
    completed_lessons: frozenset[str],
) -> EnrollmentDenial | None:
    if not course.is_open:
        return EnrollmentDenial.COURSE_CLOSED
    if not course.required_lessons.issubset(completed_lessons):
        return EnrollmentDenial.PREREQUISITES_MISSING
    if course.remaining_seats <= 0:
        return EnrollmentDenial.COURSE_FULL
    return None


facts = CourseFacts(
    is_open=True,
    required_lessons=frozenset({"L1", "L2"}),
    remaining_seats=1,
)

assert preliminary_decision(
    facts, frozenset({"L1", "L2"})
) is None
assert preliminary_decision(
    facts, frozenset({"L1"})
) is EnrollmentDenial.PREREQUISITES_MISSING
~~~

Hàm không truy cập CSDL, không gửi email, không tạo bản ghi. Với cùng dữ kiện, nó trả cùng kết quả: đây là một **đơn vị nghiệp vụ gắn kết và dễ kiểm thử**.

### 16.2. Hợp đồng ghi có trách nhiệm bảo toàn bất biến

~~~python
from typing import Protocol


class EnrollmentWriter(Protocol):
    def try_register(
        self, course_id: str, learner_id: str
    ) -> str:
        """Ghi đăng ký hoặc báo lỗi có cấu trúc.

        Hợp đồng triển khai:
        - không đăng ký trùng theo quy tắc đã xác định;
        - không cho số chỗ âm;
        - kiểm tra trạng thái còn hợp lệ ở thời điểm ghi;
        - trả enrollment_id chỉ sau khi commit thành công.
        """
        ...
~~~

Trong ứng dụng thực, interface có thể trả một `Result` với các loại `COURSE_FULL`, `ALREADY_ENROLLED`, `DATABASE_UNAVAILABLE` thay vì dùng `str` và ngoại lệ. Mẫu trên nhấn mạnh **ranh giới trách nhiệm của thao tác ghi**, chưa phải một adapter triển khai đầy đủ.

### 16.3. Service điều phối, không tự thực hiện SQL

~~~python
class EnrollmentService:
    def __init__(self, writer: EnrollmentWriter):
        self._writer = writer

    def register(
        self,
        course_id: str,
        learner_id: str,
        facts: CourseFacts,
        completed_lessons: frozenset[str],
    ) -> str | EnrollmentDenial:
        denial = preliminary_decision(facts, completed_lessons)
        if denial is not None:
            return denial
        return self._writer.try_register(
            course_id, learner_id
        )
~~~

Hàm `preliminary_decision` là một **kiểm tra trên snapshot**. Từ lúc kiểm tra đến lúc ghi, người khác có thể lấy chỗ cuối cùng. Vì vậy `EnrollmentWriter.try_register` phải có **kiểm tra có thẩm quyền và xử lý đồng thời**; không thể coi `preliminary_decision` là bằng chứng đã đăng ký thành công.

Một thiết kế đầy đủ hơn còn phải xác minh người học **đã đăng nhập, có quyền và đã thực sự hoàn tất các bài tiên quyết từ nguồn tin cậy**; không nên tin toàn bộ `facts` và `completed_lessons` do client gửi để quyết định ghi. Mẫu này cố ý giới hạn vào **chia trách nhiệm**.

### 16.4. Kiểm thử service mà không kết nối CSDL

~~~python
class FakeEnrollmentWriter:
    def __init__(self):
        self.calls: list[tuple[str, str]] = []

    def try_register(
        self, course_id: str, learner_id: str
    ) -> str:
        self.calls.append((course_id, learner_id))
        return "enrollment-001"


fake = FakeEnrollmentWriter()
service = EnrollmentService(fake)

result = service.register(
    "CS-101",
    "learner-7",
    facts,
    frozenset({"L1", "L2"}),
)
assert result == "enrollment-001"
assert fake.calls == [("CS-101", "learner-7")]

result = service.register(
    "CS-101",
    "learner-8",
    facts,
    frozenset({"L1"}),
)
assert result is EnrollmentDenial.PREREQUISITES_MISSING
assert len(fake.calls) == 1
~~~

Test này chứng minh **service gọi/không gọi writer theo chính sách sơ bộ**, không chứng minh adapter SQL đã chống tranh chấp chỗ. Để kiểm tra bất biến lưu trữ phải có **integration test và concurrency test** với cơ chế lưu trữ thật hoặc môi trường tương ứng.

### 16.5. Cohesion và coupling trong ví dụ

| Thành phần | Trách nhiệm | Phụ thuộc |
| --- | --- | --- |
| `preliminary_decision` | Quy tắc sơ bộ thuần trên `CourseFacts` | Các kiểu dữ liệu miền |
| `EnrollmentService` | Điều phối ca sử dụng đăng ký | Quy tắc miền và `EnrollmentWriter` |
| `EnrollmentWriter` | Hợp đồng ghi đăng ký và bảo đảm bất biến | Không chỉ định driver |
| Adapter SQL cụ thể | Thực thi giao dịch, xử lý constraint, ánh xạ lỗi | Driver, schema, kết nối |
| HTTP controller | Parse request, xác thực, ánh xạ phản hồi | Service và hợp đồng HTTP |

Thay cách tính điều kiện tiên quyết chủ yếu tác động **chính sách**; thay driver CSDL chủ yếu tác động **adapter**; thay định dạng HTTP chủ yếu tác động **controller**. Đó là lợi ích của những ranh giới có ý nghĩa.

## 17. Các thay đổi lan truyền: cách kiểm tra kiến trúc qua kịch bản

Thay vì tranh luận trừu tượng “mô-đun này đủ nhỏ chưa?”, hãy đặt những kịch bản thay đổi:

1. **Đổi cơ sở dữ liệu** từ SQLite sang PostgreSQL.
2. **Thêm quy tắc tiên quyết**: phải hoàn tất nhóm bài bắt buộc.
3. **Thay nhà cung cấp email**.
4. **Công bố API mới** nhưng vẫn giữ API cũ cho mobile app.
5. **Thêm báo cáo** mà không ảnh hưởng đến đường đăng ký.

Với mỗi thay đổi, hãy viết:

~~~text
Thay đổi:
    ...

Mô-đun dự kiến phải sửa:
    ...

Mô-đun không nên phải sửa:
    ...

Giao diện có phải đổi không?
    ...

Bất biến nào cần kiểm tra lại?
    ...
~~~

### 17.1. Mục tiêu là giới hạn phạm vi sửa đổi

Ví dụ khi thay driver:

- Mong đợi: sửa adapter CSDL và cấu hình kết nối.
- Không mong đợi: sửa công thức tính điểm, kiểm tra tiên quyết, mã hiển thị khóa học.

Nếu mọi thay đổi thường phải sửa rất rộng, phụ thuộc có thể đang **dính với chi tiết triển khai** hoặc trách nhiệm bị phân tán.

### 17.2. Có lúc thay đổi xuyên nhiều mô-đun là hợp lý

Nếu đặc tả nghiệp vụ thay đổi từ “một người một lần đăng ký” thành “một người có thể đăng ký nhiều đợt”, ta có thể phải sửa:

- Kiểu định danh đăng ký.
- Quy tắc nghiệp vụ.
- Ràng buộc CSDL.
- API và màn hình.
- Kiểm thử.

Đây là thay đổi **xuyên suốt thực sự**. Mục tiêu không phải che giấu mọi thay đổi, mà là tránh **lan truyền không cần thiết** do phụ thuộc sai.

## 18. Tái sử dụng mã và bẫy “shared/common”

Tái sử dụng là một lý do hợp lý để tạo module chung, nhưng phải cân nhắc **độ ổn định của khái niệm được chia sẻ**.

Ví dụ hợp lý:

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class CourseId:
    value: str
~~~

Nếu mọi nơi thực sự đồng ý về ý nghĩa và quy tắc hợp lệ của `CourseId`, kiểu này có thể được chia sẻ. Tuy nhiên, nếu hai hệ thống dùng mã khóa học theo hai tiêu chuẩn khác nhau, bắt chúng dùng một kiểu chung có thể tạo coupling sai.

### 18.1. Nhân bản nhỏ đôi khi tốt hơn trừu tượng dùng chung sai

Hai module có hai hàm định dạng chuỗi tương tự:

~~~python
def learner_display_name(...):
    ...

def instructor_display_name(...):
    ...
~~~

Chúng có thể giống nhau hôm nay nhưng quy tắc về tên người học và giảng viên có thể phát triển khác nhau. Đưa vào `shared_name_formatter` quá sớm có thể khiến một thay đổi ở giảng viên ảnh hưởng người học.

Hãy chia sẻ khi **ngữ nghĩa và lý do thay đổi thực sự trùng**, không chỉ khi nhìn thấy vài dòng giống nhau. Đây là điểm cân bằng giữa **DRY** (tránh trùng lặp tri thức) và **tránh trừu tượng hóa quá sớm**.

### 18.2. Phụ thuộc vào module dùng chung có fan-in cao

Một `shared/common.py` được hàng chục nơi import trở thành **điểm có phạm vi ảnh hưởng lớn**. Sửa một hàm có thể yêu cầu kiểm thử nhiều module. Nếu thư viện chung có API hẹp và ổn định, điều đó chấp nhận được; nếu chứa nhiều chức năng không liên quan, nó là một nguồn coupling khó kiểm soát.

## 19. Coupling không chỉ ở cấp import: CSDL và mạng

Hai service có thể không import mã của nhau nhưng vẫn **phụ thuộc chặt** vì dùng cùng schema CSDL hoặc giả định cùng định dạng thông điệp.

### 19.1. Dùng chung bảng dữ liệu

~~~text
Enrollment Service ----+
                       +----> courses table
Reporting Service -----+
~~~

Nếu cả hai tự đọc và ghi các cột nội bộ của bảng `courses`, đổi schema có thể buộc sửa cả hai. Hơn nữa, reporting có thể vô tình cập nhật dữ liệu mà enrollment sở hữu.

Cần phân biệt:

- **Dùng chung nguồn dữ liệu có hợp đồng ổn định**.
- **Dùng chung quyền sửa vào cấu trúc nội bộ**.

Cách giảm coupling có thể gồm API đọc, read model, sự kiện miền, view hoặc schema được quản lý phiên bản; mỗi cách có **chi phí dữ liệu, độ trễ và nhất quán** khác nhau.

### 19.2. Giao tiếp đồng bộ qua mạng

~~~text
Enrollment Service
      |
      | HTTP request
      v
Notification Service
~~~

Nếu enrollment chờ email được gửi xong mới trả thành công, **độ sẵn sàng và độ trễ** của notification ảnh hưởng trực tiếp đến đăng ký.

Đôi khi điều đó đúng vì nghiệp vụ yêu cầu phản hồi xác nhận tức thì. Nhưng nếu email chỉ là thông báo phụ, có thể phát sự kiện sau khi ghi đăng ký và xử lý bất đồng bộ.

### 19.3. Bất đồng bộ không có nghĩa không phụ thuộc

~~~text
Enrollment Service
      |
      | event: EnrollmentCreated
      v
Message Broker
      |
      v
Notification Consumer
~~~

Coupling theo **thời điểm chờ** có thể giảm, nhưng hai phía vẫn phụ thuộc vào:

- Schema và ý nghĩa sự kiện.
- Quy tắc version.
- Đảm bảo chuyển phát (có thể trùng/lệch thứ tự).
- Idempotency và xử lý thất bại.
- Thời điểm dữ liệu trở nên nhất quán.

**Không có “zero coupling” chỉ vì chuyển từ HTTP sang message queue.** Phụ thuộc được chuyển từ lời gọi đồng bộ sang **hợp đồng sự kiện và hành vi phân tán**.

### 19.4. Contract versioning

Nếu service A phát:

~~~json
{
  "event_type": "EnrollmentCreated",
  "schema_version": 1,
  "course_id": "CS-101",
  "learner_id": "learner-7"
}
~~~

và sau đó đổi ý nghĩa `course_id` hoặc bỏ trường `learner_id`, consumer cũ có thể hỏng. Hợp đồng sự kiện cần quy tắc tương thích ngược hoặc nâng phiên bản, cùng kiểm thử giữa bên phát và bên nhận.

Đó là một dạng **coupling ngữ nghĩa**, không đo được bằng đếm import.

## 20. Gắn kết, coupling và độ phức tạp thuật toán

Cấu trúc module không làm biến mất chi phí thuật toán bên trong. Một mô-đun có gắn kết cao vẫn có thể chứa thuật toán \(O(n^2)\); một mô-đun phụ thuộc thấp vẫn có thể gọi mạng hàng nghìn lần.

### 20.1. Gọi qua ranh giới có chi phí khác nhau

| Ranh giới | Chi phí điển hình cần cân nhắc |
| --- | --- |
| Lời gọi hàm trong cùng tiến trình | Thường nhỏ, không bằng 0; phụ thuộc runtime và cách gọi |
| Truyền cấu trúc lớn giữa các lớp | Có thể chỉ truyền tham chiếu hoặc sao chép tùy thiết kế |
| Serialize/deserialize JSON | Phụ thuộc kích thước dữ liệu và định dạng |
| Gọi cơ sở dữ liệu | I/O, lập kế hoạch, index, khóa, giao dịch |
| Gọi dịch vụ mạng | Độ trễ, băng thông, timeout, lỗi, retry |
| Phát và xử lý sự kiện | Broker, serialize, lưu trữ, chuyển phát, tính nhất quán |

Không nên chia một thao tác nhỏ thành 20 microservice chỉ để “mỗi service làm một việc”. Độ trễ mạng và quản lý lỗi có thể lớn hơn rất nhiều so với lợi ích chia code.

### 20.2. N+1 query: ranh giới đẹp vẫn có thể gây chậm

~~~python
def report_titles(course_ids, repository):
    return [
        repository.find_title(course_id)
        for course_id in course_ids
    ]
~~~

Nếu mỗi `find_title` tạo một truy vấn SQL riêng, danh sách \(n\) ID tạo ra khoảng \(n\) lần round-trip, dù hàm có trách nhiệm rất rõ.

Có thể bổ sung một **giao diện batch** phù hợp:

~~~python
def report_titles(course_ids, repository):
    return repository.find_titles(course_ids)
~~~

Giao diện batch giảm số lượt gọi, nhưng cần hợp đồng rõ về **thứ tự kết quả, ID không tồn tại, ID trùng và kích thước batch tối đa**. Tối ưu hiệu năng không nên làm mất tính đúng của mô hình.

### 20.3. Đánh đổi giữa che giấu và kiểm soát hiệu năng

Che giấu chi tiết SQL tốt cho bảo trì, nhưng nếu giao diện quá hạn chế, người gọi có thể tạo hàng nghìn truy vấn nhỏ. Thiết kế interface phải bảo toàn **khả năng thực hiện công việc hiệu quả**, không chỉ giấu mọi chi tiết.

Đôi khi một hợp đồng nghiệp vụ như `get_progress_for_many_learners(ids)` tốt hơn 1.000 lần gọi `get_progress(id)`.

## 21. Kiểm thử là phép thử thực tế của ranh giới mô-đun

Một mô-đun có trách nhiệm rõ và phụ thuộc minh bạch thường dễ kiểm thử:

- Test **quy tắc thuần** mà không mở mạng.
- Test **service điều phối** với fake/mock adapter.
- Test **adapter SQL** với cơ sở dữ liệu phù hợp.
- Test **API contract** giữa client và server.
- Test **tích hợp** cho những bất biến cần nhiều module phối hợp.

### 21.1. Kiểm thử chính sách thuần

~~~python
def test_preliminary_enrollment_decision():
    course = CourseFacts(
        is_open=True,
        required_lessons=frozenset({"L1"}),
        remaining_seats=2,
    )
    assert preliminary_decision(
        course, frozenset()
    ) is EnrollmentDenial.PREREQUISITES_MISSING
    assert preliminary_decision(
        course, frozenset({"L1"})
    ) is None
~~~

Test này **không phụ thuộc DB driver hoặc HTTP**, nên ít nguồn gây lỗi ngẫu nhiên. Nhưng nó không chứng minh đường giao dịch ghi là an toàn đồng thời.

### 21.2. Kiểm thử interface bằng fake

~~~python
class AlwaysMissingCourseReader:
    def get(self, course_id: str) -> Course | None:
        return None


assert display_course_title(
    "missing", AlwaysMissingCourseReader()
) == "Không tìm thấy khóa học"
~~~

Fake giúp kiểm thử nhanh các nhánh trong service. Tuy vậy, fake và adapter thật có thể khác nhau về **lỗi, thứ tự, giao dịch và cách xử lý dữ liệu thiếu**.

### 21.3. Contract test giúp tránh fake “quá dễ tính”

Nếu `CourseReader.get` có hợp đồng:

- Trả `Course` khi tồn tại.
- Trả `None` khi không tồn tại.
- Báo lỗi riêng khi kho dữ liệu không truy cập được.

thì cả adapter trong RAM và adapter SQL nên được kiểm tra về những hành vi tương ứng trong phạm vi triển khai. Nếu fake luôn trả dữ liệu thành công, nó không giúp phát hiện trường hợp lỗi CSDL.

**Không phải mọi phụ thuộc đều thay được bằng fake trong kiểm thử tích hợp**. Giao dịch, khóa và ràng buộc CSDL phải được kiểm tra với hệ thống thật hoặc một môi trường đủ tương đồng.

### 21.4. Thay đổi kiến trúc cần test hồi quy

Khi tách mô-đun, ta kỳ vọng **hành vi quan sát được không thay đổi** nếu đây chỉ là refactor. Cần test:

- Kết quả thành công.
- Mọi lý do từ chối.
- Thứ tự ưu tiên các điều kiện.
- Sự kiện/tác dụng phụ.
- Xử lý timeout và rollback.
- Những đầu vào biên, dữ liệu thiếu và quyền truy cập.

Tách module thành công về mặt cú pháp nhưng làm thay đổi **quy tắc nghiệp vụ** không phải refactor an toàn.

## 22. Những phản mẫu thiết kế thường gặp

| Phản mẫu | Dấu hiệu | Hệ quả | Hướng xem xét |
| --- | --- | --- | --- |
| **God module / God object** | Một nơi xử lý gần như mọi nghiệp vụ | Nhiều lý do thay đổi, khó kiểm thử | Chia theo khả năng và bất biến |
| **Utility dumping ground** | `utils.py` phát triển không có chủ đích | Logic rời rạc, API dùng chung quá rộng | Chuyển về nơi sở hữu ngữ nghĩa |
| **Circular dependency** | A import B, B import A | Khởi tạo khó, thay đổi cùng lúc | Tách điều phối hoặc hợp đồng đúng chỗ |
| **Shared mutable state** | Nhiều module sửa cùng biến toàn cục | Lỗi phụ thuộc thứ tự và đồng thời | Định nghĩa chủ sở hữu, truyền context |
| **Leaky abstraction** | Service phải biết bảng SQL/HTTP status nội bộ | Chi tiết hạ tầng lan vào nghiệp vụ | Port/adapter, hợp đồng miền |
| **Flag-driven multipurpose function** | Một hàm dùng nhiều cờ để làm các việc khác nhau | Nhiều nhánh và tổ hợp trạng thái | Tách ca sử dụng khi trách nhiệm khác |
| **Anemic façade** | Module chỉ chuyển tiếp hàng chục lời gọi mà không có ý nghĩa | Thêm lớp nhưng không thêm hợp đồng | Giảm tầng trung gian vô ích |
| **Over-fragmentation** | Mỗi hàm nhỏ nằm một module riêng | Điều hướng khó, nhiều cạnh phụ thuộc | Gộp nhóm chức năng cùng trách nhiệm |
| **Premature abstraction** | Tạo interface phức tạp cho một nhu cầu chưa rõ | Mã dài, sửa đổi phải qua nhiều tầng | Trừu tượng hóa khi có biên thay đổi rõ |
| **Shared database without ownership** | Nhiều service tự ý ghi cùng bảng | Coupling ngầm, xung đột bất biến | Quy định quyền sở hữu và hợp đồng ghi |
| **Distributed monolith** | Nhiều service triển khai riêng nhưng phải nâng cấp đồng thời | Chi phí mạng mà vẫn coupling chặt | Kiểm soát contract và ranh giới nghiệp vụ |

### 22.1. “Microservice” không tự bảo đảm gắn kết cao

Một hệ thống có 30 service nhỏ vẫn có thể là **distributed monolith** nếu mỗi yêu cầu nghiệp vụ cần gọi đồng bộ 15 service và mọi thay đổi schema buộc nâng cấp cùng lúc.

Đổi ranh giới triển khai mà không thay đổi **trách nhiệm, quyền sở hữu dữ liệu và hợp đồng giao tiếp** thường chỉ chuyển khó khăn từ import nội bộ sang mạng.

### 22.2. “Monolith” không tự đồng nghĩa coupling cao

Một ứng dụng triển khai chung có thể chứa các **mô-đun có ranh giới rõ, dependency graph một chiều và test độc lập**. Đây thường được gọi là *modular monolith*.

Sự khác biệt quan trọng là **tổ chức trách nhiệm và mức phụ thuộc**, không chỉ số lượng tiến trình hoặc repository.

## 23. Quy trình thiết kế và refactor có kiểm soát

Giả sử bạn nhận một tệp `course_utils.py` lớn. Thay vì tách theo cảm giác, hãy làm:

**Bước 1 — Liệt kê hành vi quan sát được.** Hàm nào được gọi công khai? Kết quả, lỗi và tác dụng phụ hiện tại là gì?

**Bước 2 — Nhóm theo lý do thay đổi.** Quy tắc đánh giá, điều kiện đăng ký, trạng thái khóa học, gửi thông báo và lưu trữ có thay đổi cùng nhau không?

**Bước 3 — Xác định dữ liệu và bất biến.** Ai sở hữu `remaining_seats`, `completed_lessons` hoặc trạng thái `published`? Ai có quyền sửa?

**Bước 4 — Vẽ đồ thị phụ thuộc hiện tại.** Những import, lời gọi API, bảng CSDL dùng chung và định dạng sự kiện nào đang liên kết các phần?

**Bước 5 — Định nghĩa một ranh giới có giá trị.** Chọn một khả năng nghiệp vụ có thể mô tả rõ, ví dụ `enrollment_policy`.

**Bước 6 — Tạo hợp đồng nhỏ.** Xác định đầu vào/đầu ra, lỗi, tiền điều kiện, hậu điều kiện và tác dụng phụ; tránh để interface lộ chi tiết không cần thiết.

**Bước 7 — Tách quy tắc thuần khỏi hạ tầng.** Các phép tính và quyết định thuần thường dễ viết test trước; adapter kết nối CSDL/mạng cần test riêng.

**Bước 8 — Đưa dependency vào qua tham số hoặc constructor** nếu có lý do cần thay thế/kiểm thử; không tạo interface cho mọi thứ một cách máy móc.

**Bước 9 — Cập nhật import và xử lý chu trình.** Nếu tạo chu trình mới, xem lại ranh giới trách nhiệm; đừng chỉ chuyển import vào trong hàm để che vấn đề.

**Bước 10 — Chạy test hồi quy và test tích hợp.** Refactor không được làm thay đổi điều kiện đăng ký, lưu kết quả hay kiểm tra quyền.

**Bước 11 — Đo hiệu năng và chi phí tương tác.** Xem có N+1 query, serialize dư thừa hoặc lời gọi mạng nối tiếp không.

**Bước 12 — Đánh giá sau khi dùng.** Ranh giới mới có làm sửa một quy tắc trở nên tập trung hơn không? Các interface có thật sự được tái sử dụng/kiểm thử dễ hơn không?

### 23.1. Phân chia theo từng bước nhỏ

Một chiến lược an toàn:

~~~text
Trạng thái A: một module lớn
      |
      v
Trích xuất hàm thuần có test
      |
      v
Đưa thao tác I/O qua một adapter rõ nghĩa
      |
      v
Tạo interface cho ranh giới cần thay thế
      |
      v
Đổi import và di chuyển mã theo trách nhiệm
      |
      v
Kiểm thử lại hợp đồng và hiệu năng
~~~

Tách theo từng bước cho phép xác định **thay đổi nào gây lỗi**. Làm một lần tất cả — đổi kiến trúc, sửa nghiệp vụ, chuyển công nghệ và tối ưu — khiến lỗi khó truy nguyên.

## 24. Bài tập thực hành có hướng dẫn giải

### Bài 1 — Nhận diện cohesion

**Đề:** Mô-đun `misc.py` gồm `calculate_grade`, `send_email`, `connect_db` và `format_money`. Tính gắn kết có mạnh không?

**Gợi ý giải:** thường yếu, vì các hàm phục vụ nhiều trách nhiệm và có lý do thay đổi khác nhau. Nên đặt tại nơi sở hữu chức năng tương ứng: grading, notification, infrastructure hoặc finance. Nhưng số tệp cụ thể còn phụ thuộc quy mô.

### Bài 2 — Một module nhiều hàm có thể gắn kết cao không?

**Đề:** `grading_policy.py` có `validate_scores`, `weighted_average` và `grade_band`. Có nhất thiết phải tách thành ba module?

**Gợi ý giải:** không. Nếu các hàm cùng phục vụ chính sách chấm điểm và thay đổi cùng nhau, chúng có gắn kết cao dù nằm chung một mô-đun.

### Bài 3 — Data coupling và stamp coupling

**Đề:** Hàm chỉ cần `learner_id` nhưng nhận toàn bộ đối tượng `UserProfile` có 40 trường. Nguy cơ gì?

**Gợi ý giải:** coupling với cấu trúc hồ sơ, có thể phải sửa khi schema thay đổi. Truyền `learner_id` có thể rõ hơn. Tuy nhiên, nếu hàm thực sự cần nhiều thuộc tính để bảo vệ bất biến, truyền kiểu miền đúng nghĩa vẫn hợp lý.

### Bài 4 — Control coupling

**Đề:** Một hàm `process(course, mode)` xử lý `mode="publish"`, `"grade"` hoặc `"email"`. Vì sao dễ bảo trì kém?

**Gợi ý giải:** các nhánh có trách nhiệm và lý do thay đổi khác nhau, làm hàm trở thành điểm coupling qua cờ điều khiển. Tách thành các thao tác nghiệp vụ và một lớp điều phối khi cần; không phải mọi tham số chế độ đều xấu.

### Bài 5 — Hướng phụ thuộc

**Đề:** `EnrollmentService` gọi trực tiếp `psycopg.connect` và thực thi SQL. Làm sao giảm phụ thuộc vào driver?

**Gợi ý giải:** định nghĩa một port như `EnrollmentWriter` có hợp đồng ghi đăng ký, và một SQL adapter triển khai port. Service nhận port qua dependency injection; composition root chọn adapter.

### Bài 6 — Dependency injection

**Đề:** Vì sao việc truyền `CourseReader` vào constructor giúp test dễ hơn so với tự tạo kết nối CSDL trong service?

**Gợi ý giải:** có thể thay bằng fake/in-memory reader để kiểm tra logic không cần CSDL thật; service chỉ cần giao diện, không phải công nghệ lưu trữ.

### Bài 7 — Chu trình import

**Đề:** `enrollment.py` import `notifications.py`, còn `notifications.py` lại import `enrollment.py`. Nên giải quyết thế nào?

**Gợi ý giải:** xác định ai sở hữu việc điều phối; thường application service gọi hai khả năng hoặc phát sự kiện theo hợp đồng. Tách kiểu chung nếu cần, không chỉ chuyển import vào trong hàm để giấu chu trình.

### Bài 8 — Bất biến tiến độ

**Đề:** Quy tắc: mỗi bài học chỉ được tính hoàn thành một lần. Ai nên kiểm soát quy tắc này?

**Gợi ý giải:** mô-đun sở hữu tiến độ nên cung cấp thao tác `complete(lesson_id)` và quản lý tập ID đã hoàn thành. Các module khác đọc kết quả qua giao diện; tầng CSDL cần ràng buộc thích hợp khi có nhiều tiến trình.

### Bài 9 — Fan-in và fan-out

**Đề:** `shared_ids` được 15 module import, nhưng chỉ import một module chuẩn. Có thể kết luận nó kém chất lượng không?

**Gợi ý giải:** không. Nó có fan-in cao và fan-out thấp; có thể là một hợp đồng dùng chung ổn định. Cần xem các kiểu ID có cùng ngữ nghĩa và API có đang thay đổi gây ảnh hưởng lớn không.

### Bài 10 — “Đổi SQL nhưng phải sửa nghiệp vụ”

**Đề:** Đổi tên cột `courses.title` khiến mã `grading` và `notifications` phải sửa. Đây là dấu hiệu gì?

**Gợi ý giải:** chi tiết schema CSDL bị rò rỉ sang các module không sở hữu lưu trữ. Có thể gom truy cập dữ liệu qua adapter/repository và dùng kiểu dữ liệu miền/DTO phù hợp.

### Bài 11 — Ranh giới bất đồng bộ

**Đề:** Chuyển gửi email sau đăng ký từ HTTP đồng bộ sang phát sự kiện có xóa hết coupling không?

**Gợi ý giải:** không. Nó có thể giảm coupling về thời gian chờ, nhưng vẫn còn schema sự kiện, version, chuyển phát trùng, idempotency và nhất quán dữ liệu.

### Bài 12 — N+1 query

**Đề:** Một hàm gọi `repository.find_title(id)` cho 5.000 ID, mỗi lần tạo một truy vấn SQL. Cách chia module có thể đúng nhưng hiệu năng ra sao?

**Gợi ý giải:** tạo khoảng 5.000 lượt truy vấn, có thể rất chậm do độ trễ I/O. Cân nhắc một interface batch `find_titles(ids)` có hợp đồng rõ về kết quả, ID thiếu và giới hạn kích thước.

### Bài 13 — Shared/common

**Đề:** Hai module có đoạn mã định dạng gần giống. Có nên chuyển ngay vào `shared_utils`?

**Gợi ý giải:** chỉ khi **ngữ nghĩa và lý do thay đổi** thật sự chung. Nếu một nơi phục vụ tên người học, nơi kia tên giảng viên với quy tắc tương lai khác nhau, trừu tượng dùng chung có thể tạo coupling không cần thiết.

### Bài 14 — Kiểm thử đơn vị và tích hợp

**Đề:** `preliminary_decision` đã qua mọi unit test với fake writer. Có thể kết luận đồng thời tranh chấp chỗ cuối đã an toàn không?

**Gợi ý giải:** không. Unit test chỉ chứng minh service xử lý snapshot đúng. Cần test adapter và giao dịch thực tế để bảo đảm không vượt sức chứa khi hai yêu cầu ghi đồng thời.

### Bài 15 — Modulith và microservice

**Đề:** Một ứng dụng monolith có các feature module rõ ràng, không import vòng và test tốt. Nó có nhất thiết coupling cao vì triển khai cùng tiến trình không?

**Gợi ý giải:** không. **Ranh giới triển khai** khác **ranh giới trách nhiệm**. Modular monolith có thể có gắn kết tốt và coupling được kiểm soát; microservice vẫn có thể coupling chặt qua mạng và schema.

### Bài 16 — Phép thử thay đổi

**Đề:** Muốn thêm quy tắc “khóa học yêu cầu hoàn thành ít nhất 80% bài tiên quyết” mà không sửa controller hoặc adapter CSDL, có thể tổ chức ở đâu?

**Gợi ý giải:** đặt quy tắc trong `enrollment_policy` hoặc thành phần sở hữu điều kiện tiên quyết. Controller và adapter cung cấp dữ kiện theo hợp đồng đã xác định. Nếu cần dữ liệu bổ sung, giao diện có thể phải mở rộng có kiểm soát; không hứa mọi thay đổi đều không ảnh hưởng nơi khác.

### Bài 17 — Interface quá rộng

**Đề:** Một hàm chỉ đọc tên khóa học nhưng phụ thuộc `SystemManager` có 100 phương thức. Nên cải thiện thế nào?

**Gợi ý giải:** phụ thuộc vào hợp đồng hẹp như `CourseTitleReader.get_title` thay vì toàn hệ thống. Cần tránh tạo một interface chỉ đổi tên mà vẫn lộ 100 khả năng.

### Bài 18 — Trách nhiệm của composition root

**Đề:** Vì sao code khởi động được phép biết cả `SqlCourseReader` và `CourseService`, còn logic `CourseService` nên ít biết chi tiết SQL?

**Gợi ý giải:** composition root có nhiệm vụ **lắp ghép các triển khai**. Service có nhiệm vụ thực hiện ca sử dụng theo hợp đồng. Tập trung lựa chọn công nghệ ở nơi lắp ghép giúp giảm phụ thuộc kỹ thuật trong chính sách nghiệp vụ.

## 25. Checklist đánh giá một ranh giới mô-đun

~~~text
[ ] Mỗi mô-đun có một trách nhiệm có thể diễn đạt rõ.
[ ] Các hàm bên trong có lý do thay đổi tương đối liên quan.
[ ] Không gom hàm chỉ vì đều “hữu ích” hoặc cùng thời điểm chạy.
[ ] Dữ liệu và bất biến có chủ sở hữu rõ.
[ ] Giao diện công khai nhỏ nhưng đủ cho ca sử dụng.
[ ] Người gọi không cần biết chi tiết nội bộ không cần thiết.
[ ] Không lạm dụng cờ để ghép những trách nhiệm không liên quan.
[ ] Không truyền cấu trúc khổng lồ khi chỉ cần vài giá trị.
[ ] Phụ thuộc có hướng và có chủ đích.
[ ] Tôi đã rà soát chu trình import/gọi chéo.
[ ] Những chi tiết CSDL/mạng được đặt trong adapter phù hợp.
[ ] Trừu tượng và DI thật sự làm rõ ranh giới, không chỉ thêm lớp.
[ ] Không biến shared/common thành nơi chứa mọi thứ.
[ ] Thay đổi nhỏ thường có phạm vi sửa đổi dự đoán được.
[ ] Cùng một bất biến không bị nhiều nơi tự triển khai khác nhau.
[ ] Có unit test cho quy tắc thuần và integration test cho adapter.
[ ] Giao dịch và dữ liệu đồng thời được kiểm tra ở nguồn có thẩm quyền.
[ ] Phụ thuộc qua SQL, event schema và API cũng được tính đến.
[ ] Tôi đã xét N+1 query, độ trễ, serialize và tài nguyên.
[ ] Việc chia module không tự biến thành quá nhiều microservice.
[ ] Refactor được bảo vệ bằng kiểm thử hành vi và đo hiệu năng.
~~~

**Kết luận:** **Tính gắn kết** giúp xác định những chức năng và dữ liệu **nên nằm cùng một ranh giới vì cùng trách nhiệm**. **Mức phụ thuộc** giúp xác định một ranh giới phải **biết những gì về các ranh giới khác** và thay đổi ở một nơi có thể lan sang đâu. Hai câu hỏi bổ sung cho nhau: *“Những gì thuộc về nhau?”* và *“Những gì cần biết về nhau?”*

Trong nền tảng học tập, việc chia rõ **chính sách đăng ký, tiến độ, chấm điểm, lưu trữ và thông báo** giúp mã dễ suy luận, kiểm thử và phát triển hơn. Nhưng thiết kế tốt không đồng nghĩa mỗi hàm một tệp, mọi nơi đều có interface, hay hệ thống phải dùng microservice. Hãy bắt đầu từ **bất biến và lý do thay đổi**, chọn **hợp đồng vừa đủ**, kiểm soát **hướng phụ thuộc**, rồi kiểm chứng bằng **test, đồ thị phụ thuộc, kịch bản thay đổi và chi phí chạy thực tế**. Mục tiêu cuối cùng là một hệ thống **đúng về hành vi, dễ sửa mà ít ảnh hưởng dây chuyền, và có thể thích nghi khi yêu cầu cùng công nghệ thay đổi**.
