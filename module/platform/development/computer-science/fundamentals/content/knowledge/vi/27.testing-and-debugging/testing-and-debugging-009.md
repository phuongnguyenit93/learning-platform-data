# Tái hiện lỗi, thu hẹp tình huống và tạo ví dụ tối thiểu

Trong phát triển phần mềm, một báo cáo như “chức năng lọc người dùng thỉnh thoảng cho kết quả sai” mới mô tả **triệu chứng**. Để tìm được nguyên nhân và sửa lỗi có cơ sở, ta cần biến triệu chứng thành một tình huống có thể chạy lại, xác định phần nào thực sự gây ra sai lệch, rồi tạo một ví dụ nhỏ nhất có thể giải thích và kiểm chứng vấn đề.

Bài học thuộc chủ đề **Kiểm thử và gỡ lỗi** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Các kỹ thuật dưới đây vận dụng tư duy tính toán, điều kiện logic, luồng điều khiển, trạng thái chương trình, kiểm thử và tìm kiếm có hệ thống. Chúng áp dụng được cho hàm nhỏ, ứng dụng web, cơ sở dữ liệu, dịch vụ mạng và hệ thống phân tán.

## 1. Phân biệt ba mục tiêu

| Công việc | Câu hỏi cần trả lời | Sản phẩm cần có |
| --- | --- | --- |
| **Tái hiện lỗi** (*reproduce*) | Làm những gì để quan sát lại cùng một sai lệch? | Các bước, đầu vào, môi trường, kết quả mong đợi và kết quả thực tế |
| **Thu hẹp tình huống** (*isolate/narrow down*) | Thành phần, dữ liệu hoặc điều kiện nào cần thiết để lỗi xuất hiện? | Phạm vi nghi vấn nhỏ hơn, các giả thuyết đã được kiểm chứng |
| **Tạo ví dụ tái hiện tối thiểu** (*minimal reproducible example*, MRE) | Có thể bỏ những gì mà vẫn giữ đúng lỗi? | Đoạn mã, dữ liệu và lệnh chạy ngắn gọn, độc lập ở mức hợp lý |

Ba mục tiêu liên quan với nhau nhưng không đồng nhất. Một lỗi có thể tái hiện được trong ứng dụng lớn mà chưa biết chỗ sai. Một MRE cho thấy vấn đề rất rõ nhưng chưa chắc chứng minh được *nguyên nhân gốc*. Ngược lại, việc đoán trúng một dòng mã khả nghi cũng chưa đủ nếu không chứng minh được lỗi xảy ra và bản sửa khắc phục đúng hành vi sai.

Phân biệt thêm ba khái niệm:

- **Triệu chứng:** điều quan sát được, chẳng hạn API trả HTTP 500 hoặc danh sách lọc có phần tử không hợp lệ.
- **Điều kiện kích hoạt:** đầu vào, trạng thái hay thời điểm khiến triệu chứng xuất hiện, chẳng hạn giá trị chuỗi `"false"` được dùng như một cờ Boolean.
- **Nguyên nhân gốc:** cơ chế làm hệ thống vi phạm yêu cầu, chẳng hạn chương trình dùng quy tắc truthiness của chuỗi thay vì chuyển đổi dữ liệu theo hợp đồng đầu vào.

Một lỗi cũng cần có **tiêu chí xác định đúng/sai** (*test oracle*): đặc tả, bất biến, ví dụ được chấp nhận hoặc kết quả chuẩn để đối chiếu. Nếu chưa biết hành vi mong đợi, ta có thể đang xem một tính năng hợp lệ như lỗi.

## 2. Ghi nhận đủ thông tin để tái hiện

Trước khi thay đổi mã, hãy viết một “công thức tái hiện” mà người khác có thể làm theo. Một bản ghi hữu ích gồm:

| Trường | Câu hỏi cụ thể |
| --- | --- |
| Kết quả mong đợi | Theo yêu cầu, chương trình phải trả gì hoặc giữ bất biến nào? |
| Kết quả thực tế | Kết quả sai, mã lỗi, thông báo ngoại lệ hoặc trạng thái bất thường là gì? |
| Điểm bắt đầu | Dữ liệu ban đầu, trạng thái đăng nhập, cơ sở dữ liệu, cấu hình là gì? |
| Các bước | Theo thứ tự nào, với lệnh, đường dẫn API hoặc hành động nào? |
| Môi trường | Phiên bản mã, runtime, thư viện, hệ điều hành, múi giờ, feature flag liên quan? |
| Tần suất | Xảy ra ở mọi lần chạy hay chỉ một số lần? Đã quan sát bao nhiêu lần? |
| Bằng chứng | Assertion thất bại, log có mốc thời gian, stack trace, request ID hay ảnh chụp phù hợp? |

Ví dụ một báo cáo có thể kiểm chứng:

> Khi trường `active` trong dữ liệu đầu vào có giá trị chuỗi `"false"`, hàm lấy tên người dùng đang hoạt động vẫn đưa người dùng đó vào kết quả. Mong đợi: không đưa vào. Thực tế: có đưa vào. Chạy cùng một đoạn mã với đầu vào này cho kết quả sai ở mọi lần thử đã thực hiện.

Một báo cáo chỉ nói “lọc sai, sửa giúp” thiếu cả đầu vào lẫn tiêu chí xác định lỗi. Người nhận sẽ phải tự đoán nhiều điều, khiến quá trình tìm lỗi kéo dài và dễ đi sai hướng.

### 2.1. Xác định trạng thái ban đầu

Cùng một thao tác có thể cho kết quả khác nhau do trạng thái ẩn: cache, cookie, biến toàn cục, dữ liệu còn từ ca kiểm thử trước, transaction chưa kết thúc, hàng đợi sự kiện hoặc thứ tự khởi chạy dịch vụ.

Hãy mô tả cách đưa hệ thống về trạng thái biết trước, ví dụ dùng bộ dữ liệu kiểm thử cố định, khởi động lại tiến trình, tạo cơ sở dữ liệu tạm hoặc cô lập phiên làm việc. Chỉ làm sạch **môi trường kiểm thử được phép thay đổi**; không xóa dữ liệu thật chỉ để tái hiện.

### 2.2. Cố định các biến có thể ảnh hưởng

Với lỗi phụ thuộc môi trường, cần ghi lại những yếu tố có khả năng làm thay đổi hành vi:

- Mã nguồn tại commit nào, phiên bản trình biên dịch/runtime và các phụ thuộc đã khóa phiên bản.
- Hệ điều hành, kiến trúc CPU, cấu hình, cờ tính năng và biến môi trường có liên quan.
- Ngày giờ, múi giờ, locale, định dạng số và thời gian giả lập nếu chương trình sử dụng chúng.
- Bộ dữ liệu, thứ tự xử lý, random seed (nếu dùng ngẫu nhiên), tải hệ thống và số luồng xử lý.
- Mạng và dịch vụ ngoài: độ trễ, timeout, dữ liệu phản hồi và quyền truy cập.

Không cần sao chép mọi biến môi trường. Chỉ giữ thông tin giúp tái hiện và kiểm tra giả thuyết; ẩn token, mật khẩu, thông tin cá nhân và dữ liệu nhạy cảm trong log hoặc ví dụ chia sẻ.

## 3. Quy trình tái hiện có kiểm soát

1. **Định nghĩa sai lệch:** viết rõ “với đầu vào X, yêu cầu Y nhưng nhận Z”. Nếu có thể, diễn đạt bằng assertion.
2. **Dựng trạng thái ban đầu:** chuẩn bị dữ liệu, phiên bản mã và cấu hình đã ghi nhận.
3. **Chạy theo các bước xác định:** thực hiện đúng một chuỗi thao tác, lưu đầu ra, stack trace và thời điểm.
4. **Chạy lại:** xác định lỗi có tái hiện ổn định hay không; nếu không ổn định, ghi số lần thất bại trên tổng lần chạy.
5. **Chọn một thay đổi có chủ đích:** thay một yếu tố để kiểm chứng giả thuyết, sau đó chạy lại cùng phép đo.

Kết quả kiểm thử có thể được biểu diễn bằng một hàm quan sát:

\[
F(\text{mã},\ \text{đầu vào},\ \text{trạng thái},\ \text{môi trường})
\longrightarrow \text{đầu ra hoặc lỗi}
\]

Muốn khẳng định yếu tố nào có ảnh hưởng, cần giữ các yếu tố khác ổn định ở mức khả thi. Nếu cùng lúc đổi dữ liệu, phiên bản thư viện và cờ cấu hình, rất khó biết thay đổi nào đã làm lỗi biến mất.

### 3.1. Lỗi ổn định và lỗi không ổn định

**Lỗi ổn định** xảy ra mỗi lần trong những điều kiện đã xác định. Đây là trường hợp thuận lợi cho kiểm thử hồi quy và thu nhỏ dữ liệu. **Lỗi không ổn định** (*intermittent/flaky*) chỉ xuất hiện ở một số lần: ví dụ do tranh chấp luồng, lịch thực thi, thời gian, thay đổi dữ liệu bên ngoài hoặc rò rỉ trạng thái giữa các ca chạy.

| Biểu hiện | Hướng kiểm tra đầu tiên |
| --- | --- |
| Chỉ hỏng khi chạy cả bộ test | Phụ thuộc thứ tự kiểm thử, trạng thái dùng chung, cache, tài nguyên chưa giải phóng |
| Chỉ hỏng trên CI hoặc một máy | Khác phiên bản, hệ điều hành, biến môi trường, phân quyền, tải và tài nguyên |
| Đôi khi timeout | Độ trễ mạng, truy vấn chậm, lock, retry, giới hạn thời gian quá ngắn |
| Chỉ hỏng với xử lý song song | Race condition, dữ liệu chia sẻ, thứ tự sự kiện, giao dịch đồng thời |
| Chỉ hỏng gần nửa đêm hoặc cuối tháng | Múi giờ, thời điểm lấy giờ, quy tắc lịch, ranh giới khoảng thời gian |

Với lỗi không ổn định, ghi nhận chẳng hạn “7 lần lỗi trên 30 lần chạy” cùng điều kiện và bằng chứng tương ứng; không mô tả thành “luôn lỗi”. Một random seed cố định giúp kiểm soát nguồn ngẫu nhiên do chương trình sử dụng nhưng **không đảm bảo** loại bỏ khác biệt do đồng thời, mạng hoặc lịch hệ điều hành. Có thể dùng đồng hồ giả, mock dịch vụ ngoài, kiểm soát thứ tự sự kiện và ghi log theo request/trace ID để chuyển lỗi khó tái hiện thành tình huống có thể lặp lại.

## 4. Thu hẹp tình huống bằng các thí nghiệm nhỏ

Khi đã có kịch bản tái hiện, mục tiêu kế tiếp là giảm số yếu tố cần suy xét. Một cách tiếp cận có hệ thống:

| Chiều cần thu hẹp | Thử nghiệm tiêu biểu | Dấu hiệu hữu ích |
| --- | --- | --- |
| **Dữ liệu** | Bỏ bớt bản ghi, cột, trường hoặc ký tự | Dữ liệu nào vẫn cần để gây lỗi? |
| **Bước thao tác** | Bỏ bước trước đó hoặc thay chuỗi 10 bước bằng 5 bước | Bước nào thực sự cần? |
| **Thành phần** | Thay mạng/DB bằng dữ liệu cố định, gọi trực tiếp một hàm | Lỗi tồn tại ở tầng nào? |
| **Cấu hình** | Đổi từng cờ tính năng, locale hoặc quyền truy cập | Điều kiện nào làm lỗi bật/tắt? |
| **Thời gian** | Cố định đồng hồ, điều khiển lịch chạy, bỏ retry | Lỗi có cần phụ thuộc thời điểm? |
| **Phiên bản** | So sánh bản tốt và bản xấu, tìm commit gây hồi quy | Thay đổi nào làm hành vi khác đi? |

### 4.1. Chia đôi phạm vi nghi vấn

Nếu có một tập hợp lớn các bước hay bản ghi và phép kiểm tra đủ ổn định, ta có thể thử giữ lại một nửa để xem lỗi còn xuất hiện không. Giữ phần gây lỗi và tiếp tục chia nhỏ. Ví dụ:

```text
16 bản ghi gây lỗi
  ├─ Giữ 8 bản ghi đầu → không lỗi
  └─ Giữ 8 bản ghi sau → vẫn lỗi
       └─ Giữ 4 bản ghi → vẫn lỗi
            └─ Giữ 2 bản ghi → vẫn lỗi
                 └─ Giữ 1 bản ghi → vẫn lỗi
```

Thao tác này gần với **tìm kiếm nhị phân** nhưng có một khác biệt quan trọng: không phải lỗi nào cũng nằm trong đúng một nửa. Nếu lỗi cần *tương tác giữa hai bản ghi thuộc hai nửa khác nhau*, cả hai nửa riêng lẻ đều không gây lỗi. Khi đó phải thử cả phần còn lại, các tập bổ sung hoặc dùng kỹ thuật **delta debugging** để loại bỏ từng nhóm phần tử mà vẫn giữ điều kiện thất bại.

Một cách diễn đạt gần với thuật toán `ddmin`:

```text
Đầu vào: tập thành phần C tạo ra đúng lỗi cần khảo sát
Lặp cho đến khi không thể thu nhỏ thêm:
    Chia C thành các nhóm có kích thước hợp lý
    Thử một nhóm; nếu giữ nguyên lỗi, đặt C = nhóm đó
    Nếu không, thử bỏ từng nhóm khỏi C
    Nếu phép bỏ nào vẫn giữ nguyên lỗi, giữ phần còn lại
    Nếu chưa giảm được, chia thành nhóm nhỏ hơn
Kết quả: C không thể giảm thêm theo phép thử đã dùng
```

Kết quả “tối thiểu” ở đây thường là **tối thiểu cục bộ** theo các thao tác loại bỏ đã thử, không phải chứng minh duy nhất hoặc nhỏ nhất tuyệt đối. Khi việc chạy kiểm tra tốn kém, ta nên ưu tiên những thao tác loại bỏ có khả năng giảm nhiều thành phần nhất và lưu các trường hợp đã thử.

### 4.2. Giữ nguyên “chữ ký lỗi” khi thu nhỏ

Sau mỗi lần lược bớt, phải kiểm tra còn **cùng hiện tượng cần tìm**. Ví dụ ban đầu trả sai danh sách; nếu bản thu nhỏ ném `KeyError` chỉ vì đã xóa trường `name`, đó là một lỗi khác, không phải tiến bộ trong việc cô lập lỗi ban đầu.

Một *chữ ký lỗi* có thể gồm điều kiện assertion sai, loại ngoại lệ, thông điệp then chốt, vị trí stack trace hoặc bất biến bị vi phạm. Không cần ép các chi tiết dễ đổi (như số dòng hay timestamp) giống hoàn toàn; điều cốt yếu là vẫn giữ cùng hành vi sai theo đặc tả.

## 5. Ví dụ xuyên suốt: từ tập dữ liệu lớn đến MRE

Giả sử một ứng dụng đọc danh sách tài khoản từ hai nguồn: dữ liệu nội bộ có `active` kiểu Boolean, còn tệp nhập ngoài có thể chứa `"true"` hoặc `"false"` dưới dạng chuỗi. Yêu cầu nghiệp vụ là **chỉ trả tên của tài khoản thực sự đang hoạt động**.

### 5.1. Kịch bản ban đầu

Chương trình Python dưới đây có một lỗi logic:

```python
def get_active_names(users):
    return [user["name"] for user in users if user["active"]]


users = [
    {"name": "An", "active": True, "source": "internal"},
    {"name": "Binh", "active": False, "source": "internal"},
    {"name": "Chi", "active": "false", "source": "import"},
    {"name": "Dung", "active": True, "source": "internal"},
]

expected = ["An", "Dung"]
actual = get_active_names(users)
print(actual)  # ['An', 'Chi', 'Dung']
assert actual == expected
```

**Quan sát:** assertion thất bại vì `"Chi"` xuất hiện trong kết quả. Đây là kết quả có thể tự kiểm tra mà không cần giao diện, cơ sở dữ liệu hoặc dịch vụ mạng. Chưa cần kết luận nguyên nhân; trước hết hãy xác nhận đầu vào, đầu ra và sự khác biệt.

### 5.2. Thu hẹp có kiểm chứng

Ta tiến hành loại bỏ các chi tiết không cần cho lỗi:

1. Bỏ bản ghi `An` và `Dung`: lỗi vẫn còn vì `Chi` vẫn được đưa vào kết quả dù không hoạt động.
2. Bỏ bản ghi `Binh`: lỗi vẫn còn.
3. Bỏ trường `source`: không ảnh hưởng đến hàm đang được kiểm tra.
4. Giữ lại đúng một bản ghi với `active = "false"` và một assertion về đầu ra.

Ví dụ tái hiện tối thiểu thu được:

```python
def get_active_names(users):
    return [user["name"] for user in users if user["active"]]


assert get_active_names([{"name": "Chi", "active": "false"}]) == []
```

Lưu đoạn trên thành `reproduce.py`, chạy trong môi trường Python 3. Câu lệnh `python reproduce.py` sẽ thất bại với `AssertionError`. Ví dụ chỉ cần hàm liên quan, một dữ liệu đầu vào và một kiểm tra kết quả mong đợi. Nó đủ ngắn để đọc, sửa và gửi cho người khác mà không cần cài thêm thư viện.

**Lưu ý:** nếu tiếp tục xóa `name`, chương trình sẽ gặp `KeyError` thay vì cho kết quả sai như ban đầu. Bản đó không còn tái hiện đúng lỗi đang nghiên cứu.

### 5.3. Từ MRE đến nguyên nhân gốc

Trong Python, một chuỗi **không rỗng** có giá trị chân lý là `True`, kể cả chuỗi `"false"`:

```python
assert bool("false") is True
assert bool("") is False
assert bool(False) is False
```

Điều kiện `if user["active"]` kiểm tra *truthiness* của giá trị đầu vào, chứ không hiểu nội dung văn bản `"false"` có nghĩa là không hoạt động. Lỗi nằm tại **ranh giới biểu diễn dữ liệu**: hai nguồn dùng hai kiểu biểu diễn cùng một khái niệm nhưng chương trình không chuẩn hóa trước khi xử lý.

Không nên vá nhanh bằng cách kiểm tra `user["active"] != "false"`: cách đó vẫn để lọt nhiều giá trị không hợp lệ, ví dụ `"FALSE"`, `" false "` hoặc số không rõ quy ước. Hãy định nghĩa hợp đồng đầu vào và chuyển đổi có kiểm soát.

### 5.4. Sửa theo hợp đồng dữ liệu và kiểm thử hồi quy

Giả sử hợp đồng cho phép Boolean thật hoặc chuỗi `"true"`/`"false"`, không phân biệt hoa thường và chấp nhận khoảng trắng bao quanh:

```python
def parse_active(value):
    if isinstance(value, bool):
        return value

    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized == "true":
            return True
        if normalized == "false":
            return False

    raise ValueError("active must be a boolean or true/false text")


def get_active_names(users):
    return [
        user["name"]
        for user in users
        if parse_active(user["active"])
    ]


assert get_active_names([{"name": "Chi", "active": "false"}]) == []
assert get_active_names([{"name": "An", "active": True}]) == ["An"]
assert get_active_names([{"name": "Binh", "active": " FALSE "}]) == []

try:
    get_active_names([{"name": "X", "active": "unknown"}])
except ValueError:
    pass  # Giá trị không hợp lệ bị từ chối theo hợp đồng.
else:
    raise AssertionError("Giá trị active không hợp lệ phải bị từ chối")
```

Ở đây MRE trở thành một **kiểm thử hồi quy**: nó phải thất bại với cách triển khai cũ và thành công sau khi sửa. Các ca bổ sung xác nhận hành vi đúng cho Boolean, chuỗi chuẩn hóa và dữ liệu sai định dạng. Trong ứng dụng thật, nên bổ sung một kiểm thử ở ranh giới nhập dữ liệu để phát hiện việc thay đổi kiểu dữ liệu từ nguồn ngoài.

Điều quan trọng: MRE giúp xác định sai lệch tại một hàm; kiểm thử tích hợp vẫn cần thiết để chắc chắn đường đi dữ liệu thực tế tạo ra đầu vào đó và bản sửa hoạt động trong toàn bộ hệ thống.

## 6. Tạo MRE tốt cho những loại lỗi khác

MRE không nhất thiết chỉ gồm một hàm. Nó là **bộ phận nhỏ nhất đủ để độc giả tái hiện chính xác hành vi**, với các phụ thuộc và bước chạy được khai báo rõ ràng.

### 6.1. Lỗi liên quan đến API hoặc mạng

Giữ một request có method, URL tương đối, header cần thiết, payload đã ẩn dữ liệu nhạy cảm và phản hồi sai. Nếu lỗi nằm ở hàm xử lý JSON, ưu tiên tách payload ra và gọi trực tiếp hàm đó. Nếu lỗi chỉ có khi mạng chậm, cần mô tả rõ timeout, thứ tự request và cách giả lập độ trễ; bỏ mạng đi có thể đồng thời làm mất lỗi.

### 6.2. Lỗi liên quan đến cơ sở dữ liệu

Giữ lại schema tối thiểu, vài bản ghi minh họa, câu SQL hoặc thao tác transaction và kết quả mong đợi. Lỗi khóa, isolation level hoặc thứ tự cập nhật thường cần hai giao dịch đồng thời; không nên đơn giản hóa thành một truy vấn đơn nếu làm vậy khiến hiện tượng biến mất.

### 6.3. Lỗi liên quan đến giao diện

Giữ component, props, state và các thao tác tạo ra lỗi. Xóa bớt CSS, API và thành phần cha khi có thể, nhưng giữ event order và vòng đời component nếu chúng là điều kiện kích hoạt. “Chỉ lỗi sau khi nhấn Lưu hai lần” là thông tin quan trọng về trạng thái và thứ tự sự kiện.

### 6.4. Lỗi liên quan đến đồng thời

Đưa ra hai tác vụ, tài nguyên chia sẻ, thứ tự thao tác gây lỗi và bất biến bị vi phạm. Việc ghi log hoặc thêm breakpoint có thể vô tình thay đổi lịch chạy và làm race condition biến mất (*Heisenbug*). Khi đó cần công cụ đồng bộ kiểm thử, lịch chạy có kiểm soát hoặc trace sự kiện thay vì kết luận lỗi đã hết.

## 7. Khi không thể tái hiện ngay

Không tái hiện được **không đồng nghĩa** với báo cáo ban đầu là sai. Xử lý theo thứ tự:

1. So sánh phiên bản mã, dữ liệu, cấu hình và trạng thái ban đầu giữa nơi xuất hiện lỗi với nơi thử lại.
2. Lấy bằng chứng cùng lần lỗi: stack trace, request ID, bản ghi truy vấn, thông điệp và mốc thời gian có liên quan.
3. Kiểm tra giả thuyết về đầu vào hiếm, ranh giới, thứ tự gọi hàm, đồng thời và thời gian.
4. Bổ sung quan sát có giới hạn (log có cấu trúc, metric, trace); tránh ghi thông tin nhạy cảm hoặc log quá nhiều làm thay đổi đáng kể hiệu năng.
5. Nếu lỗi xảy ra ngắt quãng, thử lặp trong môi trường cô lập và ghi tần suất; chọn cách kích hoạt có thể kiểm soát được.

Ví dụ: một lỗi chỉ xảy ra khi chạy toàn bộ test suite nhưng không xảy ra khi chạy riêng một test thường cho thấy **trạng thái dùng chung hoặc thứ tự chạy** là manh mối. Ta có thể thay đổi thứ tự và loại dần các test trước đó để tìm thành phần gây ô nhiễm trạng thái.

Khi chưa có cách tái hiện đáng tin cậy, báo cáo rõ mức độ bất định và điều kiện đã thử. Không nên tự gán nhãn “đã sửa” chỉ vì chạy một vài lần và chưa thấy lỗi tái xuất hiện.

## 8. Một số kỹ thuật bổ trợ

### 8.1. Binary search trên lịch sử thay đổi

Nếu biết một phiên bản cũ **đạt** kiểm thử và phiên bản mới **thất bại**, có thể thử các commit ở giữa để thu hẹp khoảng thay đổi. `git bisect` là công cụ điển hình. Điều kiện quan trọng là bài kiểm tra đủ tin cậy và cùng điều kiện môi trường có thể áp dụng trên từng phiên bản; nếu một commit không biên dịch được, cần đánh dấu trường hợp đó để bỏ qua.

Phương pháp này tìm ra *thay đổi đầu tiên làm phép kiểm tra thất bại trong phạm vi đã xét*, chưa mặc nhiên chứng minh dòng mã nào là nguyên nhân. Sau khi khoanh vùng commit, vẫn cần đọc thay đổi, kiểm chứng cơ chế và thêm test hồi quy.

### 8.2. Kiểm tra giả thuyết bằng phép so sánh đối chứng

Với ví dụ ở trên, có thể so sánh ba đầu vào chỉ khác **kiểu hoặc giá trị** của `active`:

| Đầu vào | Kết quả mong đợi | Hành vi của mã cũ |
| --- | --- | --- |
| `False` | Loại tài khoản | Loại tài khoản |
| `"false"` | Loại tài khoản | Giữ tài khoản — lỗi |
| `True` | Giữ tài khoản | Giữ tài khoản |

Phép đối chứng này hướng sự chú ý tới cách biểu diễn Boolean, thay vì tới tên người dùng, thứ tự bản ghi hoặc trường `source`.

### 8.3. Kiểm thử ranh giới và bất biến

Nhiều lỗi lộ ra ở các giá trị ranh giới: danh sách rỗng, một phần tử, số 0, giá trị cực đại, ký tự Unicode, ngày chuyển múi giờ hoặc một yêu cầu được gửi hai lần. Khi thu hẹp, đừng loại bỏ yếu tố ranh giới nếu chính nó là nguyên nhân kích hoạt.

Một **bất biến** là điều phải đúng trong mọi trạng thái hợp lệ. Ví dụ: “mọi phần tử của danh sách kết quả phải có `active` chuẩn hóa bằng `True`”. Bất biến giúp viết assertion rõ ràng ngay cả khi không biết trước toàn bộ đầu ra.

## 9. Tiêu chí đánh giá một ví dụ tái hiện tối thiểu

Trước khi gửi MRE cho đồng đội hoặc đưa vào bug report, hãy tự kiểm tra:

- **Tái hiện được:** người khác có thể làm theo hướng dẫn và thấy cùng sai lệch.
- **Có kết quả đối chiếu:** expected và actual được chỉ rõ, tốt nhất bằng assertion.
- **Tối giản có chủ đích:** chỉ giữ mã, dữ liệu, cấu hình, bước chạy cần cho cùng lỗi.
- **Tự chứa:** có hướng dẫn môi trường và phụ thuộc; tránh cần quyền truy cập bí mật hoặc dịch vụ không mô tả.
- **Giữ đúng lỗi:** việc lược bỏ không biến tình huống thành lỗi khác.
- **An toàn để chia sẻ:** dùng dữ liệu giả hoặc đã ẩn danh, không kèm khóa truy cập hay dữ liệu khách hàng.
- **Hữu ích để xác nhận bản sửa:** có thể chuyển thành kiểm thử hồi quy hoặc phép đo trước/sau.

Không phải lúc nào cũng có thể đạt mọi tiêu chí tuyệt đối. Với lỗi phụ thuộc phần cứng, mạng hoặc race condition, một MRE có thể cần môi trường chuyên biệt và nhiều bước; điều quan trọng là nêu rõ điều kiện bắt buộc và chứng minh từng phần còn lại có vai trò gì.

### Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách điều chỉnh |
| --- | --- | --- |
| Sửa ngay khi chưa lưu tình huống gây lỗi | Mất bằng chứng, khó xác nhận bản sửa | Lưu đầu vào và kiểm thử thất bại trước |
| Thay đổi nhiều biến cùng lúc | Không biết yếu tố nào tạo ra khác biệt | Thực hiện thử nghiệm một biến mỗi lượt |
| Thu nhỏ tới khi xuất hiện một ngoại lệ khác | Điều tra nhầm lỗi | Giữ điều kiện kiểm tra đúng chữ ký lỗi |
| Chỉ chạy một lần với lỗi chập chờn | Đánh giá sai độ ổn định | Ghi số lần lỗi trên tổng số lần chạy |
| Dùng dữ liệu thật trong ví dụ công khai | Rò rỉ thông tin | Dùng dữ liệu giả vẫn giữ đặc tính gây lỗi |
| Chỉ kiểm tra MRE sau khi sửa | Có thể bỏ sót lỗi trên đường tích hợp | Giữ cả test đơn vị lẫn test của luồng thực |

## 10. Mẫu báo cáo lỗi có thể áp dụng ngay

```text
Tiêu đề: [thành phần] + [hành vi sai quan sát được]

Yêu cầu / bất biến:
  ...
Kết quả mong đợi:
  ...
Kết quả thực tế:
  ...
Môi trường:
  Commit / phiên bản runtime / cấu hình liên quan / dữ liệu ban đầu
Các bước tái hiện:
  1. ...
  2. ...
  3. ...
Tần suất:
  ... lần lỗi / ... lần chạy trong cùng điều kiện
Ví dụ tối thiểu:
  Mã nguồn hoặc đường dẫn tới test + lệnh chạy
Bằng chứng:
  Assertion, log đã lược dữ liệu nhạy cảm, stack trace
Đã loại trừ:
  Các yếu tố đã thay đổi nhưng không ảnh hưởng tới lỗi
Giả thuyết / phạm vi còn nghi vấn:
  ... (phân biệt với kết luận đã chứng minh)
Kiểm thử hồi quy sau khi sửa:
  ...
```

## 11. Tự luyện tập

**Bài tập 1.** Một phép kiểm thử chỉ thất bại khi chạy sau ba phép kiểm thử khác. Hãy nêu kế hoạch thu hẹp. Gợi ý: giữ nguyên phép kiểm thử thất bại, thay đổi tập và thứ tự các phép chạy trước, kiểm tra việc dùng chung biến toàn cục, tệp tạm và dữ liệu trong cơ sở dữ liệu; sau mỗi thay đổi, xác nhận cùng assertion thất bại.

**Bài tập 2.** Một API cộng tiền trả `0.30000000000000004` khi cộng `0.1` và `0.2`, trong khi kiểm thử yêu cầu chính xác bằng `0.3`. Hãy chỉ ra phần nào cần xác định trước khi sửa. Gợi ý: cần làm rõ hợp đồng về kiểu số, độ chính xác và phép so sánh; số dấu phẩy động nhị phân có sai số biểu diễn, nên đôi khi lỗi nằm ở cách đặt assertion hoặc lựa chọn kiểu dữ liệu, không hẳn ở phép cộng.

**Bài tập 3.** Một dịch vụ xử lý song song đôi khi tăng bộ đếm ít hơn số sự kiện nhận được. Giả thuyết là cập nhật không nguyên tử. Hãy đề xuất một MRE gồm hai tác vụ cùng sửa một bộ đếm, một cách điều khiển thời điểm đọc/ghi để tái hiện, và assertion kiểm tra tổng cuối cùng. Giải thích vì sao thêm `sleep` ngẫu nhiên không đủ chứng minh nguyên nhân.

Trong thực hành, **tái hiện** biến mô tả mơ hồ thành phép kiểm tra, **thu hẹp** loại dần yếu tố không cần thiết và **ví dụ tối thiểu** làm rõ cơ chế lỗi để người khác cùng kiểm chứng. Khi giữ được đúng điều kiện thất bại xuyên suốt các bước và biến nó thành kiểm thử hồi quy, việc gỡ lỗi trở thành quá trình thử giả thuyết có bằng chứng thay vì sửa theo cảm giác.
