# Ngôn ngữ, thư viện chuẩn, môi trường thực thi và hệ sinh thái công cụ

Khi một chương trình Python đọc tệp JSON, truy vấn cơ sở dữ liệu hoặc gửi một yêu cầu HTTP, người học có thể nói «Python làm tất cả». Cách nói này thuận tiện nhưng che giấu nhiều tầng: **ngôn ngữ** quy định cú pháp và ý nghĩa của câu lệnh; **thư viện chuẩn** cung cấp những chức năng đã được đóng gói; **môi trường thực thi** thực hiện chương trình; và **hệ sinh thái công cụ** giúp viết, kiểm thử, quản lý phụ thuộc, đóng gói và triển khai.

Ví dụ, một đoạn Python dùng `json.loads` không phải đang tự cài đặt thuật toán phân tích cú pháp JSON từ đầu. Nó gọi chức năng thuộc thư viện chuẩn được hiện thực và phân phối cùng một bản cài đặt Python thích hợp. Lệnh `python` lại khởi động một hiện thực cụ thể của ngôn ngữ, như CPython, chịu ảnh hưởng của hệ điều hành và cấu hình máy. Nếu chương trình dùng một gói ngoài được tải từ kho phân phối, trách nhiệm về phiên bản, tính tương thích và an toàn phụ thuộc tiếp tục mở rộng.

Hiểu rõ các tầng giúp trả lời chính xác hơn: **Vì sao cùng mã nguồn chạy được ở máy này nhưng không chạy ở máy khác? Vì sao có thư viện phải cài thêm? Vì sao lỗi có thể xuất hiện khi đóng gói chứ không xuất hiện khi viết mã? Khi nào lỗi thuộc thuật toán, runtime, quyền hệ điều hành, mạng hay cơ sở dữ liệu?**

Bài học thuộc chương **Ngôn ngữ lập trình** của nền tảng khoa học máy tính. Trọng tâm là các nguyên lý chung, với ví dụ Python làm tuyến chính và đối chiếu Java, JavaScript trên Node.js, cùng C để nhìn rõ sự khác nhau giữa ngôn ngữ, hiện thực và công cụ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **đặc tả ngôn ngữ**, **thư viện chuẩn**, **runtime/hiện thực**, **gói bên thứ ba** và **công cụ phát triển**.
2. Giải thích vai trò của **compiler**, **interpreter**, **bytecode**, **máy ảo** và **JIT** mà không gán nhãn cứng «ngôn ngữ biên dịch» hoặc «ngôn ngữ thông dịch» cho mọi hiện thực.
3. Chọn đúng công cụ cho nhu cầu: định dạng mã, kiểm tra tĩnh, kiểm thử, gỡ lỗi, quản lý phụ thuộc, xây dựng và triển khai.
4. Hiểu **module, package, library, framework, API** và các ranh giới phụ thuộc.
5. Sử dụng các khả năng thư viện chuẩn Python cho dữ liệu, tệp, kiểm thử, mạng và SQLite trong những ví dụ cơ bản.
6. Nhận ra giới hạn của **môi trường ảo**, **lockfile**, **container**, phiên bản runtime và nền tảng hệ điều hành.
7. Phân tích các lỗi triển khai, tương thích, bảo mật và hiệu năng bằng cách xác định **tầng chịu trách nhiệm**.
8. Thiết kế một quy trình nhỏ của nền tảng học tập từ logic thuần tới I/O, kiểm thử và triển khai.

## 1. Bản đồ các tầng: đừng đánh đồng tên ngôn ngữ với toàn bộ nền tảng

Một chương trình thường tồn tại trong một chuỗi tầng phụ thuộc:

| Tầng | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Ngôn ngữ lập trình** | Viết mã theo cú pháp nào, câu lệnh có nghĩa gì? | Python, Java, JavaScript, C |
| **Thư viện chuẩn** | Bản phân phối ngôn ngữ/hiện thực cung cấp sẵn API nào? | Python `json`, `pathlib`; Java `java.util` |
| **Hiện thực và runtime** | Thành phần nào nạp và thực hiện chương trình? | CPython, JVM, Node.js, tệp thực thi native và runtime C |
| **Thư viện/gói bên thứ ba** | Ta bổ sung chức năng nào từ nhà phát triển khác? | Gói HTTP, ORM, framework web |
| **Công cụ phát triển và xây dựng** | Viết, kiểm tra, kết hợp, đóng gói chương trình thế nào? | Formatter, linter, compiler, test runner, package manager |
| **Hệ điều hành/hạ tầng** | Chương trình dùng tài nguyên gì, được phép truy cập đâu? | Tệp, tiến trình, socket, bộ nhớ, CPU, mạng |
| **Dịch vụ bên ngoài** | Chương trình trao đổi với hệ thống nào? | Máy chủ API, cơ sở dữ liệu, bộ lưu trữ đối tượng |

```mermaid
flowchart TD
    A["Mã nguồn theo quy tắc ngôn ngữ"] --> B["Trình biên dịch / bộ nạp / bộ thông dịch"]
    B --> C["Hiện thực và môi trường thực thi"]
    D["Thư viện chuẩn"] --> C
    E["Gói và thư viện bên thứ ba"] --> C
    C --> F["Hệ điều hành: bộ nhớ, tệp, tiến trình, socket"]
    F --> G["Mạng / cơ sở dữ liệu / dịch vụ"]
    H["Formatter, linter, kiểm thử, build, package manager"] -. "Hỗ trợ phát triển và phân phối" .-> A
    H -.-> B
```

Sơ đồ mang tính **khái niệm**, không phải một thứ tự tải duy nhất của mọi ngôn ngữ. Một thư viện chuẩn có thể được biên dịch thành mã máy, gói bên thứ ba có thể chạy ở cùng tiến trình hoặc gọi một dịch vụ riêng; runtime có thể vừa thực thi bytecode vừa biên dịch JIT. Các lớp có **trách nhiệm khác nhau** dù trong thực tế chúng tương tác chặt chẽ.

### 1.1. Cùng lỗi hiển thị, nguyên nhân có thể ở các tầng khác nhau

Một chương trình «không đọc được dữ liệu» có thể do:

- **Ngôn ngữ/cú pháp:** sai dấu ngoặc hoặc tên biến.
- **Thư viện:** gọi sai hàm hoặc truyền sai tham số.
- **Môi trường thực thi:** thiếu module, phiên bản không hỗ trợ cú pháp.
- **Hệ điều hành:** tệp không tồn tại hoặc không đủ quyền.
- **Mạng:** timeout, mất kết nối, DNS hoặc chứng chỉ không hợp lệ.
- **Cơ sở dữ liệu:** truy vấn sai lược đồ, quyền SQL không đủ hoặc giao dịch bị từ chối.

Biết tầng xảy ra lỗi giúp tránh «sửa thuật toán» khi nguyên nhân là một quyền truy cập bị thiếu.

## 2. Ngôn ngữ lập trình: cú pháp, ngữ nghĩa và đặc tả

**Ngôn ngữ lập trình** quy định cách biểu diễn và diễn giải chương trình. Có ba khía cạnh cần tách:

1. **Cú pháp (*syntax*):** mã nguồn viết theo cấu trúc nào là hợp lệ?
2. **Ngữ nghĩa (*semantics*):** những cấu trúc ấy có ý nghĩa tính toán gì?
3. **Các quy tắc kiểu và thư viện liên quan:** giá trị nào được chấp nhận, thao tác nào có thể áp dụng và hợp đồng API được định nghĩa ra sao?

Ví dụ Python:

```python
def tong_ba_so(a: int, b: int, c: int) -> int:
    return a + b + c


print(tong_ba_so(2, 3, 5))  # 10
```

Ở đây, `def`, dấu hai chấm và thụt đầu dòng thuộc **cú pháp**; việc đánh giá biểu thức cộng và trả giá trị thuộc **ngữ nghĩa**. Chú thích `int` giúp công cụ và người đọc hiểu kỳ vọng nhưng **không tự buộc Python kiểm tra mọi kiểu đối số tại runtime**.

### 2.1. Mã hợp lệ về cú pháp chưa chắc đúng về ý nghĩa

```python
def tinh_ty_le(da_xong: int, tong: int) -> float:
    return da_xong / tong
```

Hàm trên hợp lệ về cú pháp, nhưng với `tong=0` sẽ phát sinh lỗi; với `da_xong>tong` có thể trả tỷ lệ lớn hơn 1 dù trái quy tắc tiến độ. Ngôn ngữ không tự biết «tỷ lệ học tập phải trong khoảng 0 đến 1».

Do đó, **đặc tả nghiệp vụ và tính đúng thuật toán** là trách nhiệm riêng, không được bảo đảm chỉ bằng việc sử dụng một ngôn ngữ phổ biến.

### 2.2. Phân biệt ngôn ngữ với một hiện thực

Một ngôn ngữ có thể có **nhiều hiện thực**. Ví dụ có CPython và PyPy cho Python, hay nhiều engine JavaScript khác nhau trong trình duyệt và phía máy chủ. Các hiện thực cùng hướng tới quy tắc của ngôn ngữ nhưng có thể khác:

- Kiến trúc bộ nhớ và cơ chế thu gom rác.
- Công cụ gỡ lỗi và chẩn đoán.
- Hiệu năng và tối ưu hóa.
- Các phần mở rộng không thuộc đặc tả chung.
- Phạm vi hỗ trợ nền tảng hoặc thư viện tích hợp.

Vì thế, nói «Python chạy như thế này trên mọi hệ thống» đôi khi không chính xác nếu điều quan sát được chỉ là hành vi của **một phiên bản CPython**.

## 3. Thư viện chuẩn: bộ chức năng đi kèm một nền tảng ngôn ngữ

**Thư viện chuẩn** (*standard library*) là tập API được quy định hoặc phân phối cùng hệ ngôn ngữ/hiện thực theo thiết kế của hệ sinh thái. Nó giải quyết nhiều nhu cầu phổ biến mà người dùng không cần tự viết lại từ đầu.

Ví dụ trong Python:

| Nhu cầu | Module/API thư viện chuẩn | Ví dụ ứng dụng |
| --- | --- | --- |
| Cấu trúc đường dẫn | `pathlib` | Ghép đường dẫn tới tệp bài học |
| Đọc/ghi JSON | `json` | Chuyển dữ liệu tiến độ thành JSON |
| Đọc/ghi CSV | `csv` | Nhập danh sách điểm |
| Ngày giờ | `datetime`, `zoneinfo` | Thời hạn bài nộp có múi giờ |
| Cấu trúc dữ liệu | `collections`, `heapq` | Đếm tần suất, hàng đợi ưu tiên |
| Toán học/thống kê | `math`, `statistics` | Hàm toán học, thống kê đơn giản |
| Ghi log | `logging` | Theo dõi lỗi và sự kiện |
| Kiểm thử | `unittest` | Kiểm thử tự động |
| Làm việc với tiến trình | `subprocess` | Gọi chương trình con có kiểm soát |
| Mạng cơ bản | `socket`, `urllib.request` | Kết nối mạng, HTTP cơ bản |
| SQLite | `sqlite3` | Tương tác cơ sở dữ liệu SQLite |
| Môi trường ảo | `venv` | Tạo môi trường cài gói riêng |

Danh sách này **không có nghĩa** mọi khả năng đều hoạt động trong mọi bản cài đặt. Một số module hoặc thành phần gốc có thể phụ thuộc cách xây dựng runtime, hệ điều hành, thư viện hệ thống và gói bổ trợ của bản phân phối.

### 3.1. Ví dụ không cần gói bên thứ ba: xử lý JSON

```python
import json

raw = '{"learner_id": 101, "completed": [71, 72]}'
data = json.loads(raw)

print(data["learner_id"])  # 101
print(data["completed"])   # [71, 72]

payload = json.dumps(
    {"progress": 0.75, "is_complete": False},
    ensure_ascii=False,
)
print(payload)
```

`json.loads` chuyển văn bản JSON thành cấu trúc dữ liệu Python tương ứng; `json.dumps` chuyển đối tượng Python hợp lệ thành chuỗi JSON. Dữ liệu JSON bên ngoài vẫn phải được **xác thực lược đồ và ý nghĩa**, vì phân tích cú pháp thành công không đồng nghĩa đầu vào đáng tin cậy.

### 3.2. Ví dụ `pathlib`: biểu diễn đường dẫn thay vì nối chuỗi

```python
from pathlib import Path

data_dir = Path("course_data")
lesson_path = data_dir / "lessons" / "lesson-001.json"

print(lesson_path.name)    # lesson-001.json
print(lesson_path.suffix)  # .json
```

Đối tượng `Path` giúp biểu diễn và thao tác đường dẫn theo nền tảng, nhưng **không tự tạo tệp**, **không tự cấp quyền** và **không tự ngăn việc người dùng truyền đường dẫn ra ngoài thư mục được phép**.

### 3.3. Thư viện chuẩn không phải tất cả những gì cài được

`import json` dùng một module trong thư viện chuẩn Python. `import requests` trong môi trường có gói `requests` thường dùng **thư viện bên thứ ba**, có vòng đời phát hành và quản lý phiên bản riêng. Việc cả hai đều dùng cú pháp `import` **không nói lên nguồn gốc phân phối của module**.

**Phân biệt:** có sẵn trong thư viện chuẩn, được cài sẵn bởi một bản môi trường, và được khai báo là phụ thuộc trực tiếp của dự án là **ba tình huống khác nhau**.

## 4. Môi trường thực thi: điều gì thực sự thực hiện chương trình?

**Môi trường thực thi** (*runtime environment*) gồm hiện thực, các thành phần hỗ trợ và điều kiện cần để chương trình chạy. Tùy hệ sinh thái, runtime có thể:

- Nạp mã nguồn, bytecode hoặc tệp nhị phân.
- Quản lý đối tượng và bộ nhớ.
- Thực thi hoặc kết hợp mã thành các phép toán máy.
- Cung cấp cơ chế gọi hàm, ngoại lệ, luồng hoặc vòng lặp sự kiện.
- Kết nối tới tài nguyên hệ điều hành.

Một số ví dụ minh họa:

| Ngôn ngữ / trường hợp | Hiện thực hoặc môi trường chạy điển hình | Đầu vào chạy thường gặp |
| --- | --- | --- |
| Python | CPython | Tệp `.py`, module hoặc mã tương tác; có thể tạo bytecode nội bộ |
| Java | JVM trong một bản phân phối Java phù hợp | Bytecode `.class` hoặc ứng dụng đóng gói |
| JavaScript máy chủ | Node.js sử dụng một engine JavaScript | Mã JavaScript và các module được nạp |
| JavaScript trình duyệt | Engine của trình duyệt và Web APIs | Script/module chạy trong môi trường trang web |
| C | Chương trình native biên dịch cho nền tảng đích | Tệp thực thi và các thư viện runtime cần thiết |

Đây là **các cách thực hiện phổ biến**, không phải định nghĩa duy nhất của ngôn ngữ. Ví dụ JavaScript có thể chạy ngoài Node.js, và Python không chỉ có CPython.

### 4.1. Môi trường thực thi không đồng nhất với hệ điều hành

Một chương trình có thể dùng runtime Python nhưng vẫn bị hệ điều hành từ chối đọc tệp. Runtime thực hiện logic ngôn ngữ, trong khi OS kiểm soát những tài nguyên như tiến trình, tệp và kết nối.

Tương tự, cài đặt một gói HTTP **không làm mạng luôn hoạt động**, vì mạng cần DNS, giao thức, định tuyến, chứng chỉ và một máy chủ đang sẵn sàng.

### 4.2. Thông tin phụ thuộc phiên bản

Một chương trình sử dụng cú pháp hoặc API được thêm ở phiên bản mới có thể thất bại trên phiên bản cũ. Chẳng hạn, chú thích kiểu `list[int]` có yêu cầu phiên bản Python nhất định đối với cách dùng trực tiếp; toán tử chú thích kiểu `int | None` cũng là cú pháp có điều kiện về phiên bản.

Vì thế cần ghi rõ **phiên bản Python/Java/Node.js tối thiểu được hỗ trợ** nếu dự án sử dụng tính năng phụ thuộc phiên bản. Không nên suy ra tương thích chỉ vì tên ngôn ngữ giống nhau.

## 5. Compiler, interpreter, bytecode và JIT

Một sự nhầm lẫn phổ biến là chia ngôn ngữ thành đúng hai nhóm «biên dịch» và «thông dịch» rồi coi đặc tính đó cố định. Thực tế **biên dịch** và **thông dịch** là các **cách hiện thực, xử lý hoặc thực hiện mã**; một hệ thống có thể kết hợp nhiều bước.

### 5.1. Các thuật ngữ

- **Compiler (trình biên dịch):** chuyển mã từ một dạng biểu diễn sang dạng khác, thường để phân tích và tạo mã thực thi hoặc mã trung gian.
- **Interpreter (bộ thông dịch):** thực hiện hành vi của chương trình bằng cách diễn giải một biểu diễn của chương trình.
- **Bytecode/mã trung gian:** biểu diễn được thiết kế cho một máy ảo hoặc bộ thực thi, không nhất thiết là mã máy của CPU vật lý.
- **JIT (Just-In-Time compilation):** biên dịch trong lúc hoặc gần lúc chương trình chạy, thường phục vụ tối ưu các đoạn mã được sử dụng.
- **AOT (Ahead-Of-Time compilation):** biên dịch trước giai đoạn thực thi tương ứng.
- **Linker (bộ liên kết):** kết hợp các thành phần đã biên dịch và tham chiếu tới thư viện thành một sản phẩm dùng được theo mô hình của nền tảng.

### 5.2. Sơ đồ hai đường thực thi minh họa

```mermaid
flowchart TD
    P["Mã nguồn Python"] --> PC["Biên dịch nội bộ thành bytecode"]
    PC --> VM["Máy ảo/bộ thực thi CPython"]
    VM --> OS["Hệ điều hành và CPU"]
    J["Mã nguồn Java"] --> JC["Trình biên dịch javac"]
    JC --> CB["Bytecode Java"]
    CB --> JVM["JVM: nạp, kiểm tra và thực thi/JIT khi phù hợp"]
    JVM --> OS
```

Sơ đồ đã đơn giản hóa các bước kỹ thuật. CPython có biên dịch nội bộ từ mã nguồn sang bytecode, dù người dùng thường gọi nó là «trình thông dịch Python»; JVM có thể sử dụng nhiều cơ chế tối ưu trong runtime. Không phải mọi bản Java hoặc JavaScript đều bắt buộc có cùng chiến lược JIT.

### 5.3. JavaScript có thể được tối ưu động

Engine JavaScript hiện đại có thể phân tích, biên dịch và tối ưu mã trong quá trình chạy. Nói «JavaScript chỉ thông dịch từng dòng, nên luôn chậm hơn mọi chương trình đã biên dịch» là khái quát không đúng. Hiệu năng còn phụ thuộc **thuật toán, loại dữ liệu, hành vi runtime, mô hình I/O và bài toán cụ thể**.

### 5.4. Biên dịch không bảo đảm chương trình đúng

Một chương trình C có thể biên dịch thành công nhưng truy cập ngoài giới hạn mảng; một chương trình Java có thể qua bước biên dịch rồi vẫn ném ngoại lệ khi truy cập dữ liệu không tồn tại. Trình biên dịch kiểm tra được **một tập quy tắc**, không thay thế đặc tả nghiệp vụ, kiểm thử và phân tích tính đúng.

## 6. Cùng một bài toán, các hệ sinh thái có đường đi khác nhau

Xét yêu cầu đơn giản: cộng hai số rồi đưa kết quả ra đầu ra.

### 6.1. Python

```python
def add(a: int, b: int) -> int:
    return a + b


print(add(2, 3))  # 5
```

Lệnh chạy thường gặp là `python main.py` hoặc `python -m ten_module` trong môi trường phù hợp. Lệnh `python` trỏ tới **một bản cài đặt cụ thể** theo cấu hình máy; trên một số hệ thống, tên lệnh và đường dẫn khác.

### 6.2. Java

```java
public class Main {
    static int add(int a, int b) {
        return a + b;
    }

    public static void main(String[] args) {
        System.out.println(add(2, 3));
    }
}
```

Một quy trình truyền thống là biên dịch `javac Main.java` rồi thực thi `java Main` bằng một runtime Java tương thích. Các công cụ build có thể tổ chức nhiều nguồn, thư viện và đầu ra phức tạp hơn.

### 6.3. JavaScript chạy trên Node.js

```javascript
function add(a, b) {
  return a + b;
}

console.log(add(2, 3)); // 5
```

Trong một môi trường Node.js tương thích, có thể chạy `node main.js`. `console.log` có mặt trong nhiều môi trường JavaScript phổ biến, nhưng **các API máy chủ như hệ thống tệp, tiến trình không phải tất cả đều thuộc lõi ngôn ngữ JavaScript**.

### 6.4. C

```c
#include <stdio.h>

int add(int a, int b) {
    return a + b;
}

int main(void) {
    printf("%d\n", add(2, 3));
    return 0;
}
```

Chương trình C thường cần **trình biên dịch, liên kết và thư viện runtime** thích hợp. Tệp thực thi được tạo cho một kiến trúc/hệ điều hành/ABI cụ thể không tự động chạy trên mọi máy khác. Trong ví dụ này, `stdio.h` và `printf` thuộc thư viện chuẩn C; API socket của một hệ điều hành là một phạm vi khác.

### 6.5. Không nên so sánh theo số dòng

Những ví dụ trên có cùng mục tiêu rất nhỏ nhưng không nói được:

- Ngôn ngữ nào phù hợp nhất cho dịch vụ web lớn.
- Hệ thống nào có chi phí triển khai thấp nhất.
- Chương trình nào nhanh hơn với bộ dữ liệu thật.
- Nền tảng nào đáp ứng yêu cầu bảo mật và bảo trì.

Các câu hỏi đó cần **đặc tả hệ thống, thư viện, runtime, công cụ, đội ngũ và phép đo** chứ không chỉ so cú pháp.

## 7. Module, package, library, framework và API

Những thuật ngữ này thường xuất hiện cùng nhau nhưng không đồng nghĩa.

| Thuật ngữ | Ý nghĩa thực dụng | Ví dụ |
| --- | --- | --- |
| **Module** | Một đơn vị mã có không gian tên hoặc khả năng nạp/import | Tệp `progress.py` trong Python |
| **Package** | Cách nhóm và phân phối nhiều module hoặc tài nguyên theo quy ước hệ sinh thái | Gói Python có nhiều module |
| **Library** | Tập chức năng mà chương trình gọi để dùng | API xử lý JSON, thư viện truy cập HTTP |
| **Framework** | Khung tổ chức chương trình, thường gọi mã của ứng dụng theo vòng đời do nó quy định | Framework ứng dụng web |
| **API** | Hợp đồng giao tiếp giữa những thành phần | Hàm `parse()`, HTTP endpoint, giao diện DB |
| **SDK** | Bộ công cụ/phần mềm hỗ trợ lập trình cho nền tảng hoặc dịch vụ cụ thể | SDK của một dịch vụ bên ngoài |

Những ranh giới không luôn tuyệt đối. Một package có thể chứa library, một framework có thể được phân phối qua package manager, và API có thể là **giao diện hàm trong cùng tiến trình** chứ không nhất thiết là REST qua mạng.

### 7.1. Module giúp chia trách nhiệm

Ví dụ một cấu trúc dự án Python:

```text
learning_service/
    pyproject.toml
    src/
        learning_service/
            __init__.py
            progress.py
            storage.py
            cli.py
    tests/
        test_progress.py
```

- `progress.py`: công thức và kiểm tra dữ liệu tiến độ.
- `storage.py`: đọc/ghi từ nguồn dữ liệu.
- `cli.py`: nhận lệnh, trình bày thông báo.
- `tests/`: kiểm tra hợp đồng các hàm.

Đây là **một cách tổ chức minh họa**, không phải cấu trúc bắt buộc cho mọi dự án. Tên mô-đun và hướng import nên phản ánh trách nhiệm thực thay vì chia thành hàng chục file chỉ để làm ngắn file nguồn.

### 7.2. Import là sử dụng tên và phụ thuộc

```python
from pathlib import Path
import json

def read_json_file(path: Path) -> object:
    text = path.read_text(encoding="utf-8")
    return json.loads(text)
```

Hàm sử dụng `Path` và `json` từ thư viện chuẩn, nhận **đối tượng đường dẫn**, trả **giá trị JSON đã phân tích** và có thể phát sinh lỗi tệp hoặc lỗi JSON. Việc import không làm những lỗi I/O đó biến mất.

Trong Python, import cũng có thể **thực thi mã khởi tạo cấp module** lần đầu được nạp trong tiến trình; vì vậy nên tránh để một module chỉ chứa hàm toán học tự động kết nối mạng hoặc gửi tác vụ khi import.

### 7.3. Thư viện và framework khác cách điều khiển luồng

Khi dùng thư viện, ứng dụng thường **gọi chức năng của thư viện**. Khi dùng framework, framework thường xác định **vòng đời và điểm móc (*hooks*)** để gọi mã ứng dụng.

Đây là cách phân biệt mang tính thực hành, không phải quy tắc tuyệt đối: nhiều công cụ kết hợp cả hai kiểu. Điều quan trọng là biết **ai sở hữu luồng điều khiển**, ai quản lý tài nguyên và đâu là giao diện mở rộng chính thức.

## 8. Hệ sinh thái công cụ: từ mã nguồn tới phần mềm chạy được

**Hệ sinh thái công cụ** là tập các công cụ và quy trình hỗ trợ vòng đời phát triển, không phải một thành phần duy nhất.

| Hoạt động | Nhóm công cụ | Vấn đề giải quyết |
| --- | --- | --- |
| Viết và khám phá mã | Editor/IDE, language server | Hoàn thành mã, tìm định nghĩa, tái cấu trúc |
| Định dạng | Formatter | Quy ước khoảng trắng, thụt dòng và cấu trúc hiển thị |
| Kiểm tra tĩnh | Linter, type checker | Phát hiện một số lỗi trước khi chạy |
| Biên dịch/xây dựng | Compiler, build tool, linker | Tạo sản phẩm thực thi/phân phối |
| Kiểm thử | Test framework, runner | Kiểm tra hành vi và hồi quy |
| Gỡ lỗi | Debugger | Quan sát stack, biến và điểm dừng |
| Đo hiệu năng | Profiler/benchmark | Tìm công việc tiêu tốn CPU, bộ nhớ hoặc I/O |
| Quản lý phụ thuộc | Package manager/lockfile | Xác định và cài các gói cần thiết |
| Tự động hóa | CI pipeline | Chạy kiểm tra và build theo quy tắc chung |
| Phân phối và vận hành | Deployment, logging/metrics | Cài đặt, cập nhật và giám sát ứng dụng |

### 8.1. Mỗi công cụ bắt một nhóm lỗi khác nhau

- **Formatter** không kiểm chứng thuật toán đúng.
- **Type checker** không chứng minh mọi trường hợp nghiệp vụ.
- **Test runner** kiểm tra các ca và tính chất được viết, không bao phủ tự động mọi đầu vào.
- **Profiler** cho biết chi phí quan sát được trên dữ liệu/môi trường đo, không thay thế chứng minh Big-O.
- **Package manager** giải quyết cài gói nhưng không bảo đảm gói đó an toàn hoặc phù hợp hợp đồng.

Một quy trình chất lượng sử dụng các công cụ **bổ sung cho nhau**, không có một nút bấm «mọi thứ đều đúng».

### 8.2. Hệ sinh thái phụ thuộc cộng đồng và tổ chức

Ngoài phần mềm, hệ sinh thái còn có tài liệu, tiêu chuẩn, lịch phát hành, chính sách hỗ trợ, cộng đồng, quy ước chất lượng và kênh báo lỗi bảo mật. Một ngôn ngữ có thư viện phong phú nhưng thiếu công cụ phù hợp cho nền tảng đích có thể không phải lựa chọn tốt cho dự án cụ thể.

## 9. Quản lý gói: phụ thuộc trực tiếp, gián tiếp và tính tái lập

Giả sử dự án khai báo một gói HTTP bên thứ ba. Gói đó có thể phụ thuộc thêm các gói khác:

```mermaid
flowchart TD
    A["Ứng dụng"] --> B["Thư viện HTTP"]
    B --> C["Gói xử lý URL"]
    B --> D["Gói xử lý chứng chỉ / giao thức"]
    A --> E["Thư viện cơ sở dữ liệu"]
    E --> F["Gói hỗ trợ tương thích"]
```

Đây là **sơ đồ giả định** để minh họa đồ thị phụ thuộc, không khẳng định những package cụ thể luôn có cấu trúc như vậy.

- **Phụ thuộc trực tiếp:** dự án tự khai báo cần gói đó.
- **Phụ thuộc gián tiếp/transitive:** được đưa vào vì một phụ thuộc khác cần.
- **Phiên bản ràng buộc:** quy tắc lựa chọn phiên bản được cho phép.
- **Bản khóa phụ thuộc/lockfile:** bản ghi cụ thể các phiên bản được giải quyết theo quy trình công cụ hỗ trợ.

### 9.1. Vì sao «cùng tên gói» chưa bảo đảm tái lập?

Giả sử dự án ghi:

```text
some-library >= 2
```

Hôm nay công cụ có thể chọn một phiên bản; tháng sau lại có phiên bản mới được phép. Hai môi trường có thể cài **tập phiên bản khác nhau**, dẫn đến hành vi hoặc lỗi khác nhau.

Một quy trình tái lập thường cần:

1. Khai báo **các phụ thuộc thực sự dùng**.
2. Có cách **khóa hoặc cố định phiên bản** cho môi trường cần tái lập.
3. Xác định phiên bản **runtime và nền tảng**.
4. Kiểm soát nguồn gói, tính toàn vẹn của tệp tải về và quá trình build.
5. Kiểm thử kết quả cài đặt trên môi trường mục tiêu.

Lockfile **không tự bảo đảm tái lập tuyệt đối** nếu còn phụ thuộc hệ điều hành, compiler, biến môi trường, gói native hoặc nguồn tải thay đổi. Cách lock và khả năng tái lập thực tế phụ thuộc hệ công cụ.

### 9.2. Direct dependency không nên bị che bởi transitive dependency

Nếu mã dự án trực tiếp import một gói `B`, không nên chỉ dựa vào việc gói `A` vô tình kéo `B` vào môi trường. Khi `A` thay đổi phụ thuộc, `B` có thể biến mất.

**Nguyên tắc:** khai báo rõ những gói dự án trực tiếp sử dụng, và quản lý đồ thị giải quyết phụ thuộc theo quy trình phù hợp.

### 9.3. Nên phân biệt yêu cầu thư viện và ứng dụng

Một thư viện dùng trong nhiều dự án có thể công bố **khoảng phiên bản tương thích** để không khóa cứng môi trường của người sử dụng. Một ứng dụng cần triển khai tái lập lại thường muốn **tập phiên bản được giải quyết cụ thể**. Hai mục tiêu có thể cần hai cách quản lý khác nhau.

## 10. Môi trường ảo Python: cô lập gói, không cô lập cả hệ điều hành

**Môi trường ảo** (*virtual environment*) của Python tạo một khu vực dùng Python và gói cài đặt riêng cho một dự án. Điều này hạn chế việc hai dự án gây xung đột phiên bản gói với nhau.

Ví dụ lệnh minh họa, không yêu cầu thực hiện trong bài:

```bash
# Tạo môi trường ảo trong thư mục dự án:
python -m venv .venv

# Trên môi trường Unix-like:
source .venv/bin/activate

# Cài các phụ thuộc dự án nếu có file requirements.txt:
python -m pip install -r requirements.txt

# Chạy kiểm thử thư viện chuẩn:
python -m unittest discover -s tests
```

Trên Windows PowerShell, đường dẫn kích hoạt thông thường là:

```powershell
.\.venv\Scripts\Activate.ps1
```

**Lưu ý:** tên lệnh Python, cách kích hoạt và sự sẵn có của `pip`/`venv` tùy hệ điều hành và bản phân phối. Trên một số hệ thống, cần dùng `python3` hoặc đường dẫn tuyệt đối tới interpreter. Có thể chạy trực tiếp chương trình bằng Python nằm trong môi trường ảo mà **không cần kích hoạt**.

### 10.1. Những gì môi trường ảo thường cô lập

- Vị trí cài **nhiều gói Python** của dự án.
- Cách chọn executable và thư viện Python của môi trường.
- Các script được cài cùng gói vào khu vực tương ứng.

### 10.2. Những gì nó không tự cô lập

- **Kernel và quyền hệ điều hành**.
- Cổng mạng và dịch vụ bên ngoài.
- Bộ nhớ/CPU của máy.
- Các thư viện native bên ngoài mà gói có thể cần.
- Mọi biến môi trường, bí mật hoặc dữ liệu hệ thống.

Môi trường ảo **không phải container, máy ảo hay sandbox bảo mật**. Việc cài và chạy một package không đáng tin cậy trong `venv` vẫn có thể gây nguy hiểm cho dữ liệu và quyền của người đang chạy.

### 10.3. `pip` và `venv` không phải cùng vai trò

`venv` tạo môi trường; `pip` là công cụ cài đặt/quản lý phân phối Python trong môi trường. Trên những bản cài thông dụng, cả hai thường sẵn, nhưng cần phân biệt **khả năng của một bản phân phối** với **đặc tả của ngôn ngữ** và không giả định mọi môi trường đều đóng gói sẵn giống nhau.

## 11. Build artifact và tính tương thích nền tảng

**Mã nguồn** không nhất thiết là thứ cuối cùng được triển khai. Dự án có thể tạo **artifact** như file thực thi, gói phân phối, thư viện, image container hoặc bộ tệp phục vụ web.

### 11.1. Những yếu tố có thể ảnh hưởng khả năng chạy

| Yếu tố | Ví dụ khác biệt | Hệ quả có thể gặp |
| --- | --- | --- |
| Kiến trúc CPU | x86-64 so với ARM64 | Mã máy biên dịch riêng có thể không dùng chung |
| Hệ điều hành | Windows, Linux, macOS | Đường dẫn, syscall, thư viện native khác |
| ABI và thư viện hệ thống | Cách gọi hàm native, phiên bản runtime | Lỗi nạp thư viện hoặc liên kết |
| Phiên bản runtime | Phiên bản Python/JVM/Node.js | Cú pháp hoặc API không tương thích |
| Gói phụ thuộc | Phiên bản, bản build native | Lỗi import hoặc khác hành vi |
| Cấu hình môi trường | Biến môi trường, locale, timezone | Kết quả hoặc định dạng khác nhau |
| Tài nguyên/quyền | RAM, file permission, network | Chạy thất bại dù mã hợp lệ |

### 11.2. Cơ chế «viết một lần, chạy nhiều nơi» có điều kiện

Bytecode Java có thể giúp chia sẻ artifact giữa nhiều nền tảng **khi có JVM tương thích và các thư viện cần thiết**. Python nguồn `.py` cũng thường di chuyển được giữa hệ điều hành nếu không phụ thuộc chi tiết nền tảng và có runtime/gói phù hợp.

Tuy nhiên, **khả chuyển (*portability*) không có nghĩa bỏ qua toàn bộ phụ thuộc môi trường**. Phần mở rộng native, tệp hệ thống, quyền, font, timezone hay giao thức bên ngoài vẫn có thể gây khác biệt.

### 11.3. Container không phải máy ảo nguyên vẹn

Container ứng dụng thường gói filesystem, thư viện, runtime và cấu hình thành image, nhưng **container thông thường vẫn chia sẻ kernel với hệ điều hành chủ** theo cơ chế tương ứng. Một image dành cho môi trường Linux/kiến trúc đích không tự nhiên chạy như chương trình native trên mọi tổ hợp OS/CPU.

Container giúp **đóng gói môi trường nhất quán hơn**, không mặc nhiên bảo đảm an toàn tuyệt đối, không xóa phụ thuộc vào kernel hoặc hạ tầng mạng, và không thay thế việc quản lý bí mật hay vá lỗi.

## 12. Thư viện chuẩn và ranh giới hệ điều hành: ví dụ đọc tệp

Trong mô hình nền tảng học tập, một dịch vụ có thể đọc danh sách bài học từ tệp JSON trên đĩa. Thư viện chuẩn giúp xử lý đường dẫn và JSON, nhưng hệ điều hành vẫn quyết định việc mở tệp có thành công hay không.

```python
from pathlib import Path
import json


def load_lesson_ids(path: Path) -> list[int]:
    raw = path.read_text(encoding="utf-8")
    data = json.loads(raw)

    if not isinstance(data, list):
        raise ValueError("Dữ liệu phải là danh sách ID")
    if any(type(item) is not int or item <= 0 for item in data):
        raise ValueError("Mỗi ID phải là số nguyên dương")

    return data
```

Hàm có các lớp trách nhiệm:

1. `Path.read_text` yêu cầu hệ thống tệp đọc nội dung.
2. `json.loads` phân tích cú pháp JSON.
3. Kiểm tra kiểu và giá trị xác nhận **quy tắc nghiệp vụ**.
4. `return` chuyển dữ liệu đã kiểm tra về nơi gọi.

### 12.1. Loại lỗi khác nhau

- Tệp không tồn tại: có thể có `FileNotFoundError`.
- Không đủ quyền: có thể có `PermissionError`.
- Nội dung không phải JSON hợp lệ: `json.JSONDecodeError`.
- JSON hợp lệ nhưng không phải list ID dương: `ValueError` từ validation.

Không nên bắt **mọi lỗi** rồi trả list rỗng, vì list rỗng là dữ liệu hợp lệ trong một số trường hợp; cách làm đó che mất lỗi hạ tầng và lỗi dữ liệu.

### 12.2. Đường dẫn từ nguồn không tin cậy

Nếu API cho phép người dùng truyền tên tệp, **chỉ dùng `Path(base) / user_input` không tự bảo đảm đường dẫn nằm trong thư mục cho phép**. Cần quy tắc định danh, validation đường dẫn, quyền truy cập và kiểm soát liên kết tượng trưng (*symlink*) phù hợp với mô hình đe dọa.

Trong các dịch vụ, người dùng thường nên truy cập tài nguyên bằng **ID nghiệp vụ**, còn tầng lưu trữ chịu trách nhiệm ánh xạ ID sang vị trí tệp, thay vì cho phép nhập đường dẫn hệ thống tùy ý.

## 13. Thư viện mạng: có API HTTP không có nghĩa mạng luôn sẵn sàng

Python có công cụ HTTP cơ bản trong thư viện chuẩn như `urllib.request`. Một yêu cầu HTTP thực vẫn phụ thuộc kết nối, tên miền, chứng chỉ TLS, thời gian chờ và máy chủ.

Ví dụ mô tả chức năng đọc JSON từ một URL tin cậy:

```python
import json
from urllib.request import urlopen


def fetch_json(url: str) -> object:
    with urlopen(url, timeout=5) as response:
        data = response.read(1_000_001)
        if len(data) > 1_000_000:
            raise ValueError("Phản hồi lớn hơn giới hạn cho phép")
    return json.loads(data.decode("utf-8"))
```

Đây là **ví dụ minh họa**, không nên dùng trực tiếp như một HTTP client tổng quát trước khi xác định nguồn URL và chính sách truy cập.

### 13.1. Những điều chưa được tự giải quyết

Hàm trên chưa xử lý một cách đầy đủ:

- **URL không tin cậy** và nguy cơ yêu cầu tới địa chỉ mạng nội bộ ngoài ý muốn (*SSRF*).
- Chuyển hướng (*redirect*) tới đích không được phép.
- Định dạng nội dung, kiểu MIME và bộ mã thực tế của phản hồi.
- HTTP status, retry, backoff, circuit breaker.
- Giới hạn tài nguyên, nén nội dung và phân trang.
- Xác thực, quyền truy cập, vòng đời token và quản lý bí mật.

`timeout=5` đặt thời gian chờ cho thao tác ở tầng thư viện theo cách runtime hỗ trợ; nó **không mặc nhiên là ngân sách tổng thời gian cứng của mọi bước mạng và phân tích dữ liệu**.

### 13.2. Tầng mạng khác tầng thuật toán

Một hàm lọc danh sách có thể `O(n)`, nhưng truy vấn qua mạng mất thời gian không chỉ phụ thuộc `n`. Độ trễ kết nối, tải máy chủ và kích thước phản hồi có thể chi phối thời gian thực tế.

Nên đo **thời gian CPU**, **thời gian chờ I/O**, **số yêu cầu** và **tỷ lệ lỗi** riêng khi tối ưu hệ thống.

### 13.3. API thư viện chuẩn và thư viện bên thứ ba

Nếu dự án cần authentication phức tạp, connection pooling hoặc giao diện bất đồng bộ, có thể cân nhắc công cụ bổ sung phù hợp. Nhưng việc **cài thêm thư viện** nên dựa trên nhu cầu thật, chi phí phụ thuộc và khả năng bảo trì, không chỉ vì tên thư viện phổ biến.

## 14. Cơ sở dữ liệu: thư viện gọi API, công cụ và engine thực hiện phần còn lại

Trong Python, `sqlite3` cung cấp API truy cập SQLite trong những bản cài có hỗ trợ. Điều đó **không biến câu lệnh SQL thành cú pháp của Python**, và không có nghĩa Python tự cài đặt toàn bộ hệ cơ sở dữ liệu bằng vài dòng mã.

### 14.1. Ví dụ SQLite trong bộ nhớ

```python
from contextlib import closing
import sqlite3


def demo_courses() -> list[tuple[int, str]]:
    with closing(sqlite3.connect(":memory:")) as conn:
        with conn:
            conn.execute(
                "CREATE TABLE course ("
                "id INTEGER PRIMARY KEY, "
                "title TEXT NOT NULL)"
            )
            conn.execute(
                "INSERT INTO course (id, title) VALUES (?, ?)",
                (7, "CS Fundamentals"),
            )
            conn.execute(
                "INSERT INTO course (id, title) VALUES (?, ?)",
                (8, "Data Structures"),
            )

        rows = conn.execute(
            "SELECT id, title FROM course WHERE id >= ? ORDER BY id",
            (7,),
        ).fetchall()
        return [(int(row[0]), str(row[1])) for row in rows]


print(demo_courses())
# [(7, 'CS Fundamentals'), (8, 'Data Structures')]
```

Giải thích:

- `sqlite3.connect(":memory:")` tạo một cơ sở dữ liệu SQLite tồn tại trong bộ nhớ cho kết nối đó.
- `with conn:` quản lý commit/rollback giao dịch theo hành vi context manager của connection; **nó không tự đóng connection**.
- `closing(...)` bảo đảm gọi `close()` khi rời khối.
- `?` và tuple tham số cho phép truyền **giá trị** vào câu lệnh SQL một cách tham số hóa.
- `ORDER BY id` xác định thứ tự kết quả; không nên dựa vào thứ tự lưu vật lý của bảng.

### 14.2. Vì sao không ghép chuỗi SQL từ đầu vào?

Ví dụ không an toàn:

```python
# KHÔNG dùng cách này với dữ liệu người dùng:
unsafe_sql = "SELECT * FROM course WHERE title = '" + user_title + "'"
```

Khi biến `user_title` chứa ký tự đặc biệt hoặc nội dung ác ý, chuỗi SQL bị thay đổi ngoài ý muốn. Cần dùng **tham số hóa giá trị** theo API của driver:

```python
rows = conn.execute(
    "SELECT id, title FROM course WHERE title = ?",
    (user_title,),
).fetchall()
```

Hai dòng `user_title` và `conn` ở ví dụ này giả định đã được xác định trong ngữ cảnh của một hàm đang xử lý truy vấn. **Dấu giữ chỗ tham số dành cho giá trị**, không tự cho phép người dùng đưa vào tên bảng/cột bất kỳ; các định danh SQL động cần lựa chọn từ **danh sách cho phép** theo thiết kế.

### 14.3. Thay engine có thể làm đổi khả năng và hợp đồng

Một ứng dụng dùng SQLite cục bộ và một dịch vụ dùng hệ quản trị cơ sở dữ liệu mạng có thể cùng thực hiện câu lệnh SQL cơ bản, nhưng khác ở:

- Cơ chế kết nối và xác thực.
- Mức cô lập giao dịch, xử lý cạnh tranh và khóa.
- Kiểu dữ liệu, cú pháp đặc thù và tập tính năng.
- Chi phí mỗi lần truy vấn và yêu cầu quản lý connection pool.

**Thư viện truy cập dữ liệu/ORM** có thể che một phần khác biệt, nhưng không biến mọi hệ quản trị thành một hệ thống giống hệt nhau.

## 15. Kiểm thử và kiểm tra tĩnh thuộc vòng đời công cụ

Khi chương trình đã chia thành module, có thể kiểm tra từng trách nhiệm một cách độc lập.

### 15.1. Hàm thuần để kiểm thử

```python
def completion_rate(completed: int, total: int) -> float | None:
    if type(completed) is not int or type(total) is not int:
        raise TypeError("Cần số nguyên")
    if not (0 <= completed <= total):
        raise ValueError("Số bài không hợp lệ")
    if total == 0:
        return None
    return completed / total


print(completion_rate(3, 4))  # 0.75
print(completion_rate(0, 0))  # None
```

Đây là **hợp đồng minh họa**: khi không có bài học nào, kết quả `None` nghĩa là «chưa tính được tỷ lệ». Một hệ thống khác có thể chọn 0.0 nhưng phải nhất quán ở API và giao diện.

### 15.2. Kiểm thử bằng `unittest` của thư viện chuẩn

```python
import unittest


class CompletionRateTests(unittest.TestCase):
    def test_normal(self):
        self.assertEqual(completion_rate(3, 4), 0.75)

    def test_empty(self):
        self.assertIsNone(completion_rate(0, 0))

    def test_complete(self):
        self.assertEqual(completion_rate(5, 5), 1.0)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            completion_rate(5, 4)

    def test_wrong_type(self):
        with self.assertRaises(TypeError):
            completion_rate(True, 1)
```

Các test minh họa có thể được đặt vào module kiểm thử và chạy bằng test runner phù hợp. Chúng kiểm tra **một số trường hợp**, không phải chứng minh tự động rằng chương trình đúng cho mọi đầu vào.

### 15.3. Linter, formatter và type checker làm công việc khác nhau

Giả sử một hàm có chú thích `-> float` nhưng một nhánh trả `None`:

```python
# Đây là vấn đề hợp đồng kiểu:
def wrong_rate(total: int) -> float:
    if total == 0:
        return None
    return 1.0
```

Một type checker phù hợp có thể phát hiện mâu thuẫn giữa chú thích kiểu và nhánh `return None`. Nhưng Python khi chạy **không mặc nhiên cưỡng chế chú thích kiểu**, và một test chỉ gọi `wrong_rate(1)` sẽ không phát hiện nhánh lỗi.

Formatter lại chủ yếu thay đổi **hình thức trình bày**, không giải quyết sai hợp đồng kiểu. Các công cụ bổ sung cho nhau.

### 15.4. Kiểm thử tích hợp cần môi trường

Kiểm thử hàm thuần không cần mạng hoặc cơ sở dữ liệu thật. Nhưng kiểm thử API, migration hoặc giao dịch có thể cần một engine và cấu hình đủ giống môi trường đích. Nếu test dùng SQLite trong bộ nhớ, không thể tự suy ra các đặc tính khóa/giao dịch sẽ giống một hệ quản trị khác.

## 16. Bảo mật chuỗi cung ứng phần mềm và quyền của công cụ

Mỗi phụ thuộc được thêm vào mang theo **mã nguồn, vòng đời phát hành và rủi ro**. Một gói đến từ kho công khai không tự trở thành đáng tin cậy chỉ vì cài được.

### 16.1. Những rủi ro cần nhận diện

- Gói có tên gần giống gói quen thuộc (*typosquatting*).
- Gói hoặc tài khoản phát hành bị chiếm quyền.
- Phụ thuộc gián tiếp có lỗ hổng.
- Script xây dựng/cài đặt thực hiện lệnh với quyền của môi trường.
- Gói ngừng được bảo trì.
- Mã dùng thư viện theo cách không an toàn.

### 16.2. Các thực hành giảm rủi ro

1. Chọn gói từ **nguồn và nhà phát hành được đánh giá**.
2. Giảm số phụ thuộc không cần thiết; ưu tiên thư viện chuẩn khi đáp ứng tốt nhu cầu.
3. Quản lý phiên bản, theo dõi thông báo bảo mật và cập nhật có kiểm thử.
4. Xác minh tính toàn vẹn artifact theo khả năng của công cụ; dùng quy trình khóa phụ thuộc phù hợp.
5. Chạy build/test với **quyền tối thiểu cần thiết**.
6. Không đưa token, mật khẩu và khóa bí mật vào mã nguồn hoặc file cấu hình công khai.
7. Có quy trình kiểm tra thành phần phần mềm, nguồn gốc và giấy phép khi tổ chức yêu cầu.

**Không có biện pháp đơn lẻ nào bảo đảm tuyệt đối.** Khóa phiên bản giúp biết đang dùng bản nào, nhưng nếu bản bị khóa có lỗ hổng, hệ thống vẫn cần cập nhật; môi trường ảo không bảo vệ trước mã độc chạy cùng quyền người dùng.

### 16.3. Cẩn thận khi chạy lệnh từ tài liệu không tin cậy

Lệnh cài đặt, script cấu hình hoặc đoạn mã được sao chép từ diễn đàn có thể tải và chạy phần mềm ngoài ý muốn. Trước khi chạy cần hiểu **nguồn**, **quyền**, **tác động**, **tệp được sửa** và **mạng được liên hệ**.

Trong môi trường nhóm, nên có cơ chế review và CI thích hợp thay vì mỗi người tự chạy các lệnh lạ bằng quyền quản trị.

## 17. Hiệu năng: công cụ, runtime và thuật toán ảnh hưởng khác nhau

Một câu hỏi thường gặp là «ngôn ngữ nào chạy nhanh nhất?». Câu trả lời phụ thuộc **mô hình đo**.

### 17.1. Big-O vẫn đến từ thuật toán

Ví dụ, nếu một chương trình tìm từng ID trong một list dài `n` bằng phép tìm tuyến tính và làm vậy với `m` truy vấn, chi phí có thể là:

$$
O(mn).
$$

Nếu xây một hash set rồi tra `m` lần, trong mô hình hash có chi phí trung bình phù hợp:

$$
O(n+m)
$$

với bộ nhớ phụ khoảng `O(n)`. Thay cấu trúc dữ liệu có thể đem lại cải thiện lớn hơn việc chuyển ngôn ngữ mà giữ nguyên thuật toán bất lợi.

### 17.2. Runtime và công cụ ảnh hưởng hằng số và cơ chế tối ưu

- Compiler có thể tối ưu biểu thức và bố trí bộ nhớ.
- JIT có thể tối ưu những đoạn được thực thi nhiều.
- Runtime có thể quản lý cấp phát và thu gom rác.
- Thư viện chuẩn có thể dùng thuật toán tối ưu hoặc mã native bên dưới.
- I/O mạng/đĩa có thể chi phối tổng thời gian.

Không nên khẳng định «có JIT thì nhanh hơn» hoặc «native lúc nào cũng nhanh» khi chưa định nghĩa bài toán, cách đo và dữ liệu.

### 17.3. Warm-up, tải thực và khả năng tái lập phép đo

Với một số runtime, hiệu năng ở những lần thực thi đầu có thể khác sau khi hệ thống đã tối ưu mã hoặc làm nóng cache. Khi benchmark:

- Dùng dữ liệu và kích thước đủ đại diện.
- Tách thời gian khởi động, nạp thư viện, biên dịch và thực thi nếu mục tiêu cần.
- Đo nhiều lần và báo cách tổng hợp, không chỉ chọn lần nhanh nhất.
- Ghi phiên bản runtime, máy, hệ điều hành và cấu hình.
- Phân biệt throughput, thời gian phản hồi trung bình và độ trễ đuôi.

Kết quả trên máy phát triển không mặc nhiên phản ánh môi trường triển khai với tải đồng thời và giới hạn tài nguyên khác.

## 18. Một tình huống đầu-cuối: dịch vụ báo tiến độ học viên

Xét API: nhận `learner_id`, tìm các bài bắt buộc và bài đã hoàn thành, tính tỷ lệ, rồi trả JSON.

### 18.1. Chia trách nhiệm theo tầng

```mermaid
flowchart LR
    A["HTTP request"] --> B["Xác thực, phân quyền, validation"]
    B --> C["Repository: truy vấn ID bài học"]
    C --> D["Domain: tính tỷ lệ hoàn thành"]
    D --> E["Serialize JSON"]
    E --> F["HTTP response"]
    C -. "Driver / thư viện" .-> G["Cơ sở dữ liệu"]
    A -. "Runtime + OS" .-> H["Socket / mạng"]
```

Ở đây:

- **Ngôn ngữ** cho phép định nghĩa hàm, kiểu dữ liệu, vòng lặp và xử lý ngoại lệ.
- **Thư viện chuẩn** có thể cung cấp xử lý JSON, logging và kiểm thử.
- **Thư viện bổ sung/framework** có thể đảm nhiệm định tuyến HTTP, xác thực hay kết nối hệ quản trị cụ thể.
- **Runtime** nạp chương trình, quản lý trạng thái và thực thi lời gọi.
- **Hệ điều hành/mạng/DB** cung cấp tài nguyên và dịch vụ ngoài tiến trình.

### 18.2. Hạt nhân logic chỉ dùng dữ liệu thuần

```python
def build_progress(
    required_ids: set[int],
    completed_ids: set[int],
) -> dict[str, object]:
    total = len(required_ids)
    done = len(required_ids & completed_ids)
    rate = None if total == 0 else done / total
    return {
        "completed": done,
        "total": total,
        "rate": rate,
    }


print(build_progress({71, 72, 73}, {71, 73, 99}))
# {'completed': 2, 'total': 3, 'rate': 0.6666666666666666}
```

Hàm không biết HTTP, SQL hay file. Nó có thể được kiểm thử riêng, nhưng **không tự xác thực học viên có quyền truy cập** vào các bài đó. Việc kiểm tra quyền và nguồn dữ liệu đúng thuộc tầng ứng dụng hoặc truy cập dữ liệu.

### 18.3. Serialize phản hồi với thư viện chuẩn

```python
import json


def progress_json(
    required_ids: set[int],
    completed_ids: set[int],
) -> str:
    payload = build_progress(required_ids, completed_ids)
    return json.dumps(payload, ensure_ascii=False)


print(progress_json({71, 72}, {71}))
# {"completed": 1, "total": 2, "rate": 0.5}
```

Khi `total=0`, giá trị Python `None` được `json.dumps` chuyển thành `null` của JSON. Điều này cần có trong **hợp đồng API** để ứng dụng khách không nhầm `null` với `0.0`.

### 18.4. Những gì còn phải bổ sung trước khi vận hành

Ví dụ trên mới là hạt nhân xử lý và tạo JSON. Một dịch vụ thực cần:

- Xác thực người dùng và kiểm tra quyền xem tiến độ.
- Truy vấn CSDL đúng phạm vi người dùng/tenant.
- Quy định timeout, xử lý lỗi và retry hợp lý.
- Giới hạn kích thước yêu cầu và phản hồi.
- Quan sát log/metric, bảo vệ dữ liệu cá nhân.
- Cấu hình và bí mật triển khai an toàn.
- Test tích hợp với runtime/DB/hạ tầng mục tiêu.

Đây là minh họa cho nguyên lý **không một tầng nào một mình giải quyết toàn bộ hệ thống**.

## 19. Lựa chọn công nghệ: dựa trên hợp đồng, hệ sinh thái và đội ngũ

Việc chọn ngôn ngữ hoặc runtime không nên dựa chỉ vào một bảng xếp hạng hoặc tốc độ của một ví dụ nhỏ. Có thể đánh giá:

| Tiêu chí | Câu hỏi cần hỏi |
| --- | --- |
| Bài toán | Xử lý dữ liệu, dịch vụ mạng, ứng dụng nhúng hay giao diện? |
| Đặc tính ngôn ngữ | Kiểu dữ liệu, kiểm soát bộ nhớ, đồng thời, cách mô hình hóa lỗi có phù hợp? |
| Thư viện chuẩn | Nhu cầu cốt lõi đã được đáp ứng tốt đến đâu? |
| Gói bên thứ ba | Những thư viện cần có đã ổn định, phù hợp giấy phép và bảo mật chưa? |
| Runtime | Có chạy trên hệ điều hành, kiến trúc và môi trường đích không? |
| Quy trình build | Có tạo artifact và tái lập quá trình triển khai không? |
| Kiểm thử/quan sát | Có công cụ kiểm thử, gỡ lỗi, profiling và logging thích hợp không? |
| Nhân lực | Đội ngũ có thể duy trì và giải quyết sự cố không? |
| Tương thích | Có phụ thuộc SDK/DB hoặc công nghệ tổ chức đang dùng không? |
| Chi phí vận hành | Bộ nhớ, CPU, độ trễ, giấy phép và vòng đời hỗ trợ phù hợp không? |

### 19.1. Ví dụ lựa chọn không có đáp án duy nhất

Một chương trình phân tích CSV theo lô có thể làm tốt với Python và thư viện chuẩn. Một dịch vụ Java đang có hạ tầng JVM và công cụ quản lý phụ thuộc ổn định có thể phù hợp để bổ sung nghiệp vụ. Một thành phần C chạy trên thiết bị nhỏ có thể được lựa chọn do yêu cầu tương thích nền tảng và kiểm soát tài nguyên. JavaScript có thể hợp lý khi tổ chức cần dùng chung kiến thức hoặc một số mô hình dữ liệu giữa frontend và backend.

Những ví dụ này không phải lời khuyên «ngôn ngữ X luôn tốt cho Y»; cần cân nhắc **yêu cầu thực, giới hạn và năng lực tổ chức**.

### 19.2. Cũng có thể chọn không thêm thư viện mới

Nếu thư viện chuẩn đã xử lý JSON, CSV, đường dẫn và các bài toán đơn giản đáp ứng yêu cầu, việc thêm package chỉ vì nó phổ biến có thể làm tăng rủi ro phụ thuộc mà không thêm nhiều giá trị. Ngược lại, nếu nhu cầu là một framework web sản xuất hoặc tương tác với hệ quản trị chuyên dụng, tự cài đặt toàn bộ chức năng từ đầu có thể kém an toàn và khó bảo trì.

## 20. Những nhầm lẫn cần tránh

| Hiểu lầm | Vì sao không chính xác | Cách hiểu đúng |
| --- | --- | --- |
| «Ngôn ngữ = runtime» | Một ngôn ngữ có nhiều hiện thực | Tách cú pháp/ngữ nghĩa khỏi công cụ thực thi |
| «`import` là gói thuộc thư viện chuẩn» | Import có thể nạp gói bên thứ ba hoặc module dự án | Xác định nguồn phân phối và phụ thuộc |
| «Python không có bước biên dịch» | CPython dùng bytecode nội bộ | Biên dịch/thông dịch có thể cùng tồn tại |
| «Java chỉ chạy mã máy trực tiếp» | Cách phổ biến dùng bytecode trên JVM | Phân biệt artifact và runtime |
| «JavaScript có cùng API hệ điều hành ở mọi nơi» | Trình duyệt và Node.js cung cấp API môi trường khác | Kiểm tra runtime và quyền |
| «Thư viện chuẩn hoạt động trên mọi bản cài» | Phụ thuộc nền tảng/cách đóng gói | Kiểm tra môi trường thực tế |
| «Cài vào venv là sandbox an toàn» | Gói vẫn chạy với quyền người dùng | Venv chủ yếu cô lập môi trường gói |
| «Khóa phiên bản là đủ để tái lập tuyệt đối» | Còn nền tảng, gói native, cấu hình và build | Quản lý toàn bộ môi trường và nguồn gói |
| «Container chứa cả hệ điều hành và kernel riêng» | Container thường chia sẻ kernel host | Hiểu mô hình cô lập thực tế |
| «Compiler đã kiểm tra thì không cần test» | Lỗi nghiệp vụ vẫn có thể tồn tại | Kết hợp kiểm tra tĩnh, test và đặc tả |
| «Có HTTP library là không còn lỗi mạng» | Mạng và dịch vụ vẫn có thể lỗi | Xử lý timeout, retry và xác thực |
| «Dùng ORM thì mọi DB đều giống nhau» | Khác giao dịch, kiểu dữ liệu, giới hạn và hiệu năng | Kiểm thử với engine mục tiêu |
| «Hàm ngắn luôn `O(1)`» | Một lệnh có thể duyệt nhiều dữ liệu hoặc làm I/O | Phân tích toàn bộ công việc |
| «Gói phổ biến luôn an toàn» | Có lỗ hổng và rủi ro nguồn phát hành | Xem xét provenance, phiên bản và quyền |

## 21. Bài tập tự luyện có gợi ý

### Bài 1 — Phân loại tầng

Phân loại từng thành phần: `def`, `json.loads`, CPython, `pip`, `pathlib`, socket của OS, một gói ORM cài ngoài, `unittest`.

**Gợi ý:** `def` thuộc cú pháp Python; `json`, `pathlib` và `unittest` thuộc thư viện chuẩn; CPython là hiện thực/runtime; `pip` là công cụ cài đặt phân phối; socket ở tầng OS là tài nguyên/giao diện hệ thống, có thể được truy cập từ thư viện; ORM cài ngoài là phụ thuộc bên thứ ba.

### Bài 2 — Lỗi đến từ đâu?

Một chương trình chạy được ở máy A nhưng máy B báo `ModuleNotFoundError` đối với một package bên thứ ba. Có chắc thuật toán sai không?

**Đáp án:** chưa. Cần kiểm tra môi trường chạy, phiên bản Python, interpreter được chọn, cấu hình `sys.path`/môi trường và việc cài gói. Đây thường là vấn đề phụ thuộc hoặc môi trường, không phải bằng chứng thuật toán sai.

### Bài 3 — Ngôn ngữ và hiện thực

Vì sao không nên nói «Python là ngôn ngữ thuần thông dịch, không có bước biên dịch»?

**Gợi ý:** CPython thường biên dịch mã nguồn sang bytecode rồi thực thi bằng máy ảo; ngôn ngữ và cách hiện thực là hai khía cạnh khác nhau.

### Bài 4 — Thư viện chuẩn hay gói ngoài?

Một chương trình cần đọc JSON và xử lý đường dẫn đơn giản. Có nhất thiết cài hai thư viện bên thứ ba không?

**Đáp án:** không. Python có `json` và `pathlib` trong thư viện chuẩn. Chỉ thêm phụ thuộc nếu nhu cầu thực vượt phạm vi công cụ sẵn có hoặc có lý do kỹ thuật rõ.

### Bài 5 — Phiên bản runtime

Một dự án dùng cú pháp kiểu `int | None` nhưng máy triển khai dùng một bản Python không hỗ trợ cách viết đó. Là lỗi gì, và nên xử lý như thế nào?

**Gợi ý:** đây là vấn đề tương thích phiên bản ngôn ngữ/runtime. Xác định phiên bản tối thiểu được hỗ trợ; nâng cấp runtime hoặc viết theo cú pháp tương thích được chấp nhận.

### Bài 6 — Khóa phụ thuộc

Hai máy cùng cài một file cho phép `some-library >= 2` vào hai ngày khác nhau. Vì sao tập phiên bản có thể khác?

**Đáp án:** có thể đã xuất hiện bản phát hành mới được phép. Cần quy trình lock/giải quyết phụ thuộc, kiểm soát nguồn và runtime để tăng khả năng tái lập.

### Bài 7 — Cơ sở dữ liệu và SQL injection

Vì sao câu lệnh ghép `"WHERE title = '" + user_title + "'"` có rủi ro? Hãy nêu cách dùng tham số với SQLite.

**Đáp án:** đầu vào làm thay đổi cấu trúc câu SQL. Dùng `conn.execute("SELECT ... WHERE title = ?", (user_title,))` để truyền **giá trị**, không nối trực tiếp chuỗi tùy ý.

### Bài 8 — Kiểm thử thuần và tích hợp

Hàm `completion_rate` không truy cập mạng. API lấy dữ liệu qua CSDL rồi gọi hàm. Nên kiểm thử các phần ra sao?

**Gợi ý:** kiểm thử đơn vị với `completion_rate` trên nhiều đầu vào; kiểm thử tích hợp với lớp truy vấn, giao dịch và response trong môi trường phù hợp. Không cần CSDL thật cho mọi test của hàm toán học.

### Bài 9 — `venv` và container

Môi trường ảo Python có tự cô lập cổng mạng, quyền tệp và kernel của tiến trình khỏi hệ điều hành không?

**Đáp án:** không. `venv` chủ yếu quản lý phạm vi interpreter/gói Python; nó không phải cơ chế sandbox hay máy ảo.

### Bài 10 — Hiệu năng

Một thuật toán dò từng ID trong list qua `m` yêu cầu, list có `n` phần tử. Việc đổi sang một ngôn ngữ khác có tự thay `O(mn)` thành `O(m+n)` không?

**Đáp án:** không. Phải đổi cấu trúc dữ liệu hoặc thuật toán, ví dụ dựng set rồi tra cứu theo giả định hash phù hợp. Ngôn ngữ/runtime có thể làm thay đổi hằng số nhưng không tự sửa thuật toán.

### Bài 11 — JavaScript và môi trường

Vì sao một script dùng API hệ thống tệp của Node.js không mặc nhiên chạy trong một trang web theo cùng cách?

**Gợi ý:** lõi ngôn ngữ JavaScript và API do **môi trường chủ** cung cấp khác nhau. Trình duyệt có mô hình quyền và API riêng; Node.js cung cấp các API phía máy chủ theo runtime của nó.

### Bài 12 — Lựa chọn công cụ

Một chương trình kiểm thử đã qua nhưng phát sinh độ trễ cao khi có tải mạng. Nên chỉ chạy formatter thêm lần nữa hay cần cách phân tích khác?

**Đáp án:** formatter không đo hiệu năng. Cần quan sát metric, log, số lượng request, profiling và đo phân biệt CPU/I/O trên môi trường đại diện.

### Bài 13 — Bảo mật phụ thuộc

Một gói bên thứ ba phổ biến đã lâu không được cập nhật và có cảnh báo bảo mật. Lockfile đã khóa phiên bản đó. Có thể coi hệ thống an toàn chỉ vì lockfile không thay đổi không?

**Đáp án:** không. Lockfile giúp xác định phiên bản nhưng không tự vá lỗ hổng. Cần đánh giá và cập nhật/thay gói với kiểm thử, xem xét rủi ro nguồn phát hành.

### Bài 14 — Chọn nơi giải quyết vấn đề

Một ứng dụng có hai tiến trình cùng kiểm tra học viên chưa đăng ký khóa rồi đồng thời chèn bản ghi trùng. Nên chỉ sửa code Python, thư viện JSON hay đặt ràng buộc tại nguồn dữ liệu?

**Gợi ý:** cần ràng buộc duy nhất thích hợp ở **CSDL** để bảo đảm ngay cả khi có ghi đồng thời, kèm xử lý xung đột ở ứng dụng. Đây không phải vấn đề của `json`.

## 22. Bảng kiểm khi thiết kế, xây dựng và chạy một chương trình

1. **Ngôn ngữ:** đã hiểu cú pháp, ngữ nghĩa và những tính năng phụ thuộc phiên bản chưa?
2. **Hiện thực:** chương trình dùng CPython, JVM, Node.js hay môi trường nào?
3. **Runtime:** phiên bản, kiến trúc và điều kiện chạy tối thiểu đã được công bố chưa?
4. **Thư viện chuẩn:** nhu cầu có giải quyết được bằng API đã có hay cần gói ngoài?
5. **Phụ thuộc:** các gói trực tiếp/gián tiếp và nguồn phân phối đã được quản lý chưa?
6. **Tái lập:** có cách cố định phiên bản, cấu hình và artifact phù hợp với mục tiêu triển khai chưa?
7. **Môi trường:** venv/container/host đã được phân biệt đúng về phạm vi cô lập chưa?
8. **Build:** sản phẩm tạo ra có tương thích OS, CPU, ABI và runtime đích không?
9. **Module/API:** ranh giới giữa logic thuần, truy cập dữ liệu, mạng và giao diện đã rõ chưa?
10. **Kiểm thử:** có unit test, test tích hợp và trường hợp biên theo hợp đồng không?
11. **Kiểm tra tĩnh:** formatter, linter, type checker hoặc compiler có được dùng đúng vai trò không?
12. **Bảo mật:** có kiểm soát bí mật, quyền, nguồn gói, lỗ hổng và đầu vào không tin cậy không?
13. **Cơ sở dữ liệu:** có tham số hóa câu SQL, giao dịch và ràng buộc toàn vẹn tại đúng tầng không?
14. **Mạng:** có quy tắc timeout, xác thực, retry và xử lý lỗi phù hợp không?
15. **Quan sát:** logging, metric, profiling và thông tin phiên bản có giúp tái hiện sự cố không?
16. **Hiệu năng:** đã phân biệt độ phức tạp thuật toán với chi phí runtime và I/O chưa?
17. **Tài liệu:** người khác có thể tạo môi trường và chạy chương trình bằng các bước rõ ràng không?
18. **Bảo trì:** công cụ và phụ thuộc có thể được cập nhật an toàn theo vòng đời dự án không?

**Ghi nhớ:** **ngôn ngữ** quy định cách viết và ý nghĩa chương trình; **thư viện chuẩn** cung cấp các API phổ biến; **runtime/hiện thực** nạp và thực thi mã; còn **hệ sinh thái công cụ và gói** hỗ trợ xây dựng, kiểm thử, phân phối và vận hành. Các tầng liên quan nhưng không thay thế nhau. Một chương trình đáng tin cậy cần đồng thời **thuật toán đúng, hợp đồng rõ, phụ thuộc và phiên bản được quản lý, tương thích môi trường đích, kiểm thử phù hợp và kiểm soát tài nguyên/bảo mật**. Khi gặp lỗi, hãy xác định nó thuộc **mã nguồn, thư viện, runtime, hệ điều hành, mạng hay cơ sở dữ liệu** trước khi sửa.
