# Biểu thức điều kiện trong chương trình và sự khác nhau với logic toán học

> **Chương:** Logic và suy luận  
> **Phạm vi:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Trong toán học, ta có thể khẳng định “một người được xem tài liệu khi và chỉ khi người đó đã đăng nhập và có quyền truy cập”. Trong chương trình, khẳng định ấy phải trở thành biểu thức như `authenticated and authorized`. Trông rất giống phép **và** (\(\land\)) của logic, nhưng để chương trình hoạt động đúng còn phải biết: `authenticated` là giá trị gì, toán hạng nào được tính trước, biểu thức có ném lỗi hay làm thay đổi trạng thái không, và dữ liệu có thể mang giá trị chưa biết hay không.

Hiểu khác biệt giữa **mệnh đề toán học** và **biểu thức được thực thi trên máy** giúp viết điều kiện chính xác, chứng minh thuật toán, tránh lỗi phân quyền và xử lý dữ liệu đáng tin cậy. Bài học đi từ bảng chân trị, phép biến đổi logic và cách định nghĩa mệnh đề đến ngữ nghĩa thực tế của `if`, `and`, `or`, `not`, phép so sánh, dữ liệu thiếu và truy cập đồng thời.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt mệnh đề, vị từ, biểu thức điều kiện và câu lệnh rẽ nhánh.
2. Lập bảng chân trị cho phủ định, hội, tuyển, kéo theo và tương đương.
3. Chuyển yêu cầu bằng lời thành điều kiện logic, rồi triển khai bằng code có ngoặc nhóm rõ ràng.
4. Giải thích tính **đoản mạch (short-circuit)**, thứ tự tính toán, tác dụng phụ và sự khác biệt giữa giá trị Boolean với **truthiness**.
5. Nhận diện những chỗ phép biến đổi logic thông thường cần thêm giả định: `NULL` trong SQL, `NaN`, giá trị thiếu, ngoại lệ, phép tính không thuần và tính đồng thời.
6. Dùng bảng chân trị, kiểm thử biên và lập luận về tiền điều kiện/bất biến để bảo vệ tính đúng của biểu thức.

## 2. Mệnh đề toán học và biểu thức chương trình

### 2.1. Mệnh đề và giá trị chân lý

**Mệnh đề (proposition)** là câu khẳng định có giá trị đúng hoặc sai theo cách hiểu đang xét. Trong **logic mệnh đề cổ điển hai giá trị**, ký hiệu \(T\) (true) và \(F\) (false) là hai giá trị chân lý; một mệnh đề không đồng thời có cả hai giá trị.

Ví dụ:

- “Số 8 chia hết cho 2” là mệnh đề đúng.
- “Số 9 là số nguyên tố” là mệnh đề sai.
- “Cuốn sách này còn có thể mượn” chỉ thành mệnh đề có thể đánh giá khi xác định **cuốn sách nào** và **trạng thái tại thời điểm nào**.

Biểu thức \(x>0\) với biến \(x\) chưa gán giá trị là **vị từ (predicate)**, chưa phải một mệnh đề đóng. Khi cố định \(x=4\), vị từ có giá trị đúng; khi cố định \(x=-1\), nó có giá trị sai. Ta cũng có thể **lượng từ hóa**: \(\forall x\in\mathbb{N},\,x\ge0\) hoặc \(\exists x\in\mathbb{Z},\,x<0\).

Không phải mọi loại logic toán học đều chỉ có hai giá trị. Logic đa trị, logic trực giác và logic thời gian có những hệ quy tắc riêng. Trong bài này, phần bảng chân trị và phép biến đổi cơ bản dùng **logic mệnh đề cổ điển hai giá trị**, rồi so với ngữ nghĩa của một số ngôn ngữ và SQL.

### 2.2. Biểu thức được *đánh giá*, câu lệnh được *thực thi*

Trong một chương trình Python:

~~~python
age = 20
is_student = True

eligible = (age >= 18) and is_student
if eligible:
    print("Đủ điều kiện")
~~~

- `age >= 18` và `is_student` là biểu thức; chúng được **đánh giá** tại trạng thái hiện thời của chương trình.
- `(age >= 18) and is_student` kết hợp kết quả theo ngữ nghĩa toán tử của Python.
- `if eligible:` là **câu lệnh điều khiển luồng**, chọn khối lệnh sẽ chạy.
- `print(...)` là hành động có **tác dụng phụ**: ghi lên đầu ra.

Ký hiệu toán học \(P\land Q\) mô tả quan hệ chân lý. Nó tự thân không yêu cầu máy phải tính \(P\) trước hay \(Q\) trước, và không gọi hàm hoặc in thông báo. Một biểu thức trong ngôn ngữ lập trình có thể thực hiện các hành động như thế trong quá trình đánh giá.

### 2.3. Trạng thái và ngữ cảnh quyết định điều kiện

Biểu thức `balance >= amount` trả kết quả theo **giá trị balance và amount tại lúc đánh giá**. Nếu hai biến đổi trước khi chương trình dùng kết quả, kết luận có thể không còn phù hợp. Trong bài toán cơ sở dữ liệu, hai giao dịch đồng thời cũng có thể nhìn thấy trạng thái khác nhau tùy mức cô lập.

Để lập luận chuẩn xác, hãy nêu cả **miền dữ liệu**, **thời điểm quan sát**, **quy tắc so sánh** và **những hành động có thể làm trạng thái thay đổi**. Đây là cầu nối giữa logic, biểu diễn thông tin và hệ thống máy tính.

## 3. Các phép logic cơ bản và bảng chân trị

Ký hiệu \(P,Q\) là hai mệnh đề với giá trị T hoặc F. Các phép toán cơ bản:

- **Phủ định** \(\neg P\): đúng khi P sai.
- **Hội** \(P\land Q\): đúng khi cả P và Q đều đúng.
- **Tuyển bao hàm** \(P\lor Q\): đúng khi ít nhất một trong P hoặc Q đúng; khi cả hai đúng, kết quả vẫn đúng.
- **Kéo theo** \(P\to Q\): sai duy nhất khi P đúng và Q sai.
- **Tương đương** \(P\leftrightarrow Q\): đúng khi P và Q có cùng giá trị chân lý.
- **Tuyển loại trừ** \(P\oplus Q\): đúng khi chính xác một trong P, Q đúng.

| P | Q | ¬P | P ∧ Q | P ∨ Q | P → Q | P ↔ Q | P ⊕ Q |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F | F | T | F | F | T | T | F |
| F | T | T | F | T | T | F | T |
| T | F | F | F | T | F | F | T |
| T | T | F | T | T | T | T | F |

Theo ngữ nghĩa hai giá trị, phép kéo theo có thể được viết:

\[
P\to Q\;\equiv\;\neg P\lor Q.
\]

Vì vậy “nếu P thì Q” **không** khẳng định P đúng; khi P sai, mệnh đề kéo theo theo định nghĩa này là đúng. Đây là **kéo theo vật chất (material implication)** trong logic mệnh đề, không tự mô tả quan hệ nguyên nhân–kết quả ngoài đời.

### 3.1. Kéo theo khác với câu lệnh `if`

Xét yêu cầu “Nếu tài khoản đang hoạt động thì tài khoản phải có mã định danh”:

\[
\text{active}\to\text{hasId}.
\]

Nó tương đương điều kiện kiểm tra bất biến:

~~~python
def valid_account(active: bool, has_id: bool) -> bool:
    return (not active) or has_id
~~~

Ngược lại, câu lệnh:

~~~python
if active:
    issue_notification()
~~~

chỉ diễn tả **khi nào thực hiện** hàm `issue_notification`; nó không tạo ra một giá trị chân lý tương đương với `active → notification_sent`. Hàm có thể lỗi, làm thay đổi trạng thái hoặc không gửi thông báo được. Để kiểm tra hậu điều kiện sau một thao tác, cần xét trạng thái sau khi chạy và các trường hợp thất bại.

### 3.2. “Khi và chỉ khi” mạnh hơn “nếu”

\(P\to Q\) chỉ nói P là **điều kiện đủ** để suy ra Q trong mô hình; nó không nói Q chỉ xảy ra khi P. \(P\leftrightarrow Q\) yêu cầu cả \(P\to Q\) và \(Q\to P\).

Ví dụ, `allow = active and authorized` mô tả **khi và chỉ khi** cả hai điều kiện được đáp ứng thì cho phép. Nếu chỉ biết “người đang hoạt động và đã được cấp quyền thì có thể xem tài liệu”, chưa thể tự suy ra quy tắc cho mọi trường hợp khác: có thể còn một nhóm quyền đặc biệt. Đặc tả phải quyết định trước khi code.

## 4. Các phép biến đổi logic hữu ích

Với mệnh đề hai giá trị, có các quy tắc:

| Quy tắc | Công thức | Cách dùng |
| --- | --- | --- |
| Phủ định kép | ¬¬P ≡ P | Bỏ phủ định lặp |
| De Morgan 1 | ¬(P ∧ Q) ≡ ¬P ∨ ¬Q | Phủ định điều kiện cần đồng thời |
| De Morgan 2 | ¬(P ∨ Q) ≡ ¬P ∧ ¬Q | Phủ định điều kiện có ít nhất một |
| Giao hoán | P ∧ Q ≡ Q ∧ P; P ∨ Q ≡ Q ∨ P | Hoán vị khi chỉ quan tâm giá trị chân lý |
| Kết hợp | (P ∧ Q) ∧ R ≡ P ∧ (Q ∧ R) | Nhóm điều kiện |
| Phân phối | P ∧ (Q ∨ R) ≡ (P ∧ Q) ∨ (P ∧ R) | Viết lại cấu trúc điều kiện |
| Hấp thụ | P ∨ (P ∧ Q) ≡ P | Loại nhánh dư về mặt logic |
| Loại trừ trung gian | P ∨ ¬P ≡ T | Chỉ chắc chắn trong logic cổ điển hai giá trị |
| Mâu thuẫn | P ∧ ¬P ≡ F | Nhận diện điều kiện không thể thỏa |

Trong Python, nếu các biểu thức con **luôn trả bool và không có tác dụng phụ/ngoại lệ**, các phép biến đổi trên giữ giá trị Boolean. Nhưng chương trình còn quan tâm **thứ tự thực hiện**, vì vậy hai biểu thức tương đương về chân trị không nhất thiết tương đương về hành vi khi toán hạng gọi hàm, truy cập mạng hoặc thay đổi dữ liệu.

### 4.1. Ví dụ De Morgan trong bộ lọc

Quy tắc “không phải người đã xác minh và còn hoạt động”:

~~~python
def cannot_use_feature(verified: bool, active: bool) -> bool:
    original = not (verified and active)
    rewritten = (not verified) or (not active)
    assert original == rewritten
    return original
~~~

Với hai biến Boolean thuần, hai cách viết tương đương. Tuy nhiên, nếu `verified` và `active` được thay bằng các lời gọi hàm có tác dụng phụ hoặc có khả năng ném lỗi, cần kiểm tra việc đổi thứ tự thực thi trước khi coi hai đoạn mã là thay thế an toàn.

### 4.2. Dùng phản ví dụ để bác bỏ phép suy luận sai

Khẳng định “từ P → Q và Q suy ra P” là **khẳng định hậu quả (affirming the consequent)**, một ngụy biện. Ví dụ: “Nếu sách là sách lập trình Python thì thuộc nhóm công nghệ; sách thuộc nhóm công nghệ; vậy sách là sách Python” là không hợp lệ. Một sách về mạng cũng thuộc nhóm công nghệ.

Mẫu hợp lệ là:

- **Modus ponens:** từ P → Q và P, suy ra Q.
- **Modus tollens:** từ P → Q và ¬Q, suy ra ¬P.

Trong review code, phân biệt điều kiện **cần** và **đủ** giúp tránh kiểm tra một tín hiệu gián tiếp rồi kết luận quyền hoặc trạng thái mà tín hiệu đó không bảo đảm.

## 5. Boolean trong chương trình và quy tắc truthiness

### 5.1. Giá trị Boolean và giá trị được coi là đúng

Trong Python, `True` và `False` là hai giá trị của kiểu `bool`. Nhưng `if`, `while`, `and`, `or` còn cho phép đánh giá **truthiness** của nhiều kiểu dữ liệu khác: một giá trị được xem là đúng hoặc sai khi dùng trong ngữ cảnh điều kiện.

~~~python
assert bool(1) is True
assert bool(0) is False
assert bool("text") is True
assert bool("") is False
assert bool("False") is True   # Chuỗi không rỗng vẫn truthy.
assert bool([]) is False
assert bool([0]) is True
assert bool(None) is False
~~~

**Chuỗi `"False"` không phải giá trị Boolean `False`.** Danh sách `[0]` cũng truthy vì không rỗng, mặc dù phần tử bên trong là 0. Việc chuyển đổi ngầm có thể tiện lợi khi kiểm tra “có dữ liệu hay không”, nhưng không nên dùng nó nếu nghiệp vụ yêu cầu phân biệt **0**, **rỗng**, **chưa nhập**, **không hợp lệ** và **không được phép**.

Ví dụ:

~~~python
def show_discount(discount_percent: int | None) -> str:
    if discount_percent is None:
        return "Chưa có thông tin giảm giá"
    if discount_percent == 0:
        return "Không giảm giá"
    return f"Giảm {discount_percent}%"
~~~

Nếu thay `is None` bằng `if not discount_percent`, trạng thái chưa có thông tin (`None`) sẽ bị gộp với mức giảm 0%. **Tính đúng nghiệp vụ phụ thuộc vào phân biệt ngữ nghĩa các giá trị**, không chỉ truthiness.

### 5.2. `and` và `or` trong Python trả về toán hạng

Khi dùng `and`/`or`, Python không nhất thiết trả về `True` hoặc `False`:

~~~python
assert (0 or 10) == 10
assert ("A" and "B") == "B"
assert ([] and 5) == []
assert ("x" or "fallback") == "x"

result = None or "không có tên"
assert result == "không có tên"
~~~

Quy tắc:

- `a and b`: trả **a** nếu a falsy; nếu a truthy thì đánh giá và trả **b**.
- `a or b`: trả **a** nếu a truthy; nếu a falsy thì đánh giá và trả **b**.
- `not a`: trả một **bool** biểu diễn phủ định của truthiness của a.

Chẳng hạn `user_name = supplied_name or "Khách"` dùng được nếu muốn thay cả chuỗi rỗng, nhưng **không tương đương với kiểm tra `supplied_name is None`**. Với cấu trúc dữ liệu kết hợp kết quả, ghi nhớ `and`/`or` có thể trả giá trị gốc thay vì Boolean thuần giúp tránh lỗi kiểu và lỗi diễn giải.

Trong Java, các toán tử `&&`, `||` làm việc với biểu thức Boolean; trong JavaScript, `&&` và `||` cũng có ngữ nghĩa trả về toán hạng giống nguyên tắc truthy/falsy. **Không thể sao chép quy tắc Boolean của một ngôn ngữ sang ngôn ngữ khác mà không kiểm tra đặc tả.**

### 5.3. Hai ngôn ngữ có thể đánh giá truthiness khác nhau

Ví dụ trong JavaScript:

~~~javascript
Boolean([]) === true;       // Mảng rỗng là truthy.
Boolean("") === false;      // Chuỗi rỗng là falsy.
Boolean("false") === true;  // Chuỗi không rỗng là truthy.
Boolean(0) === false;

0 == "0";                   // true: so sánh lỏng có ép kiểu.
0 === "0";                  // false: so sánh nghiêm ngặt.
~~~

Khác Python, một mảng rỗng `[]` trong JavaScript là truthy. JavaScript có `==` với những quy tắc ép kiểu phức tạp; phần lớn điều kiện nghiệp vụ cần so sánh giá trị và kiểu rõ ràng, chẳng hạn dùng `===`, rồi chuẩn hóa dữ liệu đầu vào trước. Đây không phải kết luận rằng mọi `==` đều sai, mà là **phải hiểu ngữ nghĩa ép kiểu** trước khi coi so sánh như quan hệ bằng nhau trong toán học.

### 5.4. Khi nào nên ép kiểu Boolean tường minh?

Nếu cần lưu hoặc trả một kết quả **thực sự thuộc kiểu `bool`**, có thể dùng:

~~~python
def has_items(items: list[str]) -> bool:
    return bool(items)


def has_valid_name(name: str | None) -> bool:
    return name is not None and len(name.strip()) > 0
~~~

Câu hỏi quyết định là *điều kiện đang kiểm tra sự tồn tại, có giá trị, tính hợp lệ hay quyền truy cập?* Một biến tên `is_valid` nên thể hiện quy tắc nghiệp vụ xác định, không chỉ truthiness mơ hồ của bất kỳ dữ liệu nào được gán vào.

## 6. Short-circuit: toán hạng nào được thực thi?

### 6.1. Ngữ nghĩa đoản mạch

**Short-circuit evaluation** là cơ chế ngừng đánh giá khi toán hạng đã đủ quyết định kết quả hoặc giá trị trả về theo quy tắc toán tử.

- Với `a and b` trong Python, nếu `a` falsy thì `b` **không được đánh giá**.
- Với `a or b`, nếu `a` truthy thì `b` **không được đánh giá**.

~~~python
def fail() -> bool:
    raise RuntimeError("Không nên gọi trong trường hợp này")


assert (False and fail()) is False  # fail() không chạy.
assert (True or fail()) is True     # fail() không chạy.
~~~

Tính đoản mạch không chỉ giúp tiết kiệm chi phí mà còn **bảo vệ phép toán chỉ hợp lệ khi một điều kiện trước đã được thỏa mãn**.

~~~python
def first_is_positive(values: list[int]) -> bool:
    return len(values) > 0 and values[0] > 0


assert first_is_positive([]) is False
assert first_is_positive([3, -1]) is True
~~~

Nếu thay thứ tự thành `values[0] > 0 and len(values) > 0`, danh sách rỗng sẽ gây `IndexError`. Trong logic cổ điển, \(P\land Q\equiv Q\land P\); còn trong lập trình, khi **Q chưa được định nghĩa cho mọi trạng thái**, hai thứ tự đánh giá không có cùng hành vi.

### 6.2. Điều kiện có tác dụng phụ làm việc hoán đổi trở nên nguy hiểm

~~~python
events: list[str] = []

def check_a() -> bool:
    events.append("A")
    return False

def check_b() -> bool:
    events.append("B")
    return True

value = check_a() and check_b()
assert value is False
assert events == ["A"]  # check_b() đã bị bỏ qua.
~~~

Nếu viết `check_b() and check_a()`, giá trị Boolean cuối cùng vẫn là `False`, nhưng `events` sẽ là `["B", "A"]`. Có thể còn có ghi log, thanh toán, truy vấn mạng, cập nhật cơ sở dữ liệu hoặc ném ngoại lệ. Vì thế **tương đương về bảng chân trị không đồng nghĩa tương đương về hành vi chương trình**.

Việc tối ưu hoặc rút gọn biểu thức bằng quy tắc logic chỉ an toàn khi đã xác định:

1. Các biểu thức con có trả giá trị Boolean thuần không?
2. Chúng có thể ném ngoại lệ, không kết thúc hoặc đọc trạng thái thay đổi không?
3. Chúng có tác dụng phụ như sửa biến, ghi tệp, gửi yêu cầu không?
4. Thứ tự đánh giá có phải một phần của hợp đồng chương trình không?

### 6.3. Kiểm tra điều kiện bảo vệ trước khi truy cập dữ liệu

~~~python
def contains_admin_tag(tags: list[str] | None) -> bool:
    return tags is not None and "admin" in tags


assert contains_admin_tag(None) is False
assert contains_admin_tag(["public", "admin"]) is True
~~~

`tags is not None` là **guard**: khi tags là `None`, toán hạng phải bị bỏ qua và không gây lỗi. Đây là mẫu phổ biến khi đọc dữ liệu từ API, tệp, database hoặc một mô hình có trường tùy chọn. Tuy vậy, nếu kiểu dữ liệu có giá trị “chưa tải xong” hoặc “quyền chưa được xác minh”, quyết định trả `False` hay báo lỗi vẫn phải theo yêu cầu nghiệp vụ.

## 7. Thứ tự ưu tiên, ngoặc nhóm và phép so sánh

### 7.1. Ưu tiên toán tử trong Python

Trong số các phép logic thông dụng, **`not` có ưu tiên cao hơn `and`, `and` cao hơn `or`**. Phép so sánh như `==`, `<`, `>=` có ưu tiên cao hơn các toán tử logic này. Tuy vậy, khi viết điều kiện nghiệp vụ dài, nên dùng **ngoặc nhóm theo ý nghĩa** để người đọc dễ xác nhận.

~~~python
is_admin = False
is_owner = True
is_active = False

loose = is_admin or is_owner and is_active
explicit = is_admin or (is_owner and is_active)
assert loose == explicit
~~~

Khi chuyển yêu cầu sang code, câu “tài khoản phải hoạt động và là admin hoặc chủ sở hữu” có thể được hiểu theo hai cách:

| Cách hiểu | Biểu thức |
| --- | --- |
| Phải hoạt động, đồng thời là admin **hoặc** chủ sở hữu | `active and (admin or owner)` |
| Admin được xem dù không hoạt động; chủ sở hữu phải hoạt động | `admin or (owner and active)` |

Đây là **hai chính sách khác nhau**, không chỉ hai cách đặt dấu ngoặc. Chẳng hạn với `active=False, admin=True, owner=False`, biểu thức đầu là False, biểu thức sau là True. Muốn tránh lỗ hổng phân quyền, hãy viết **chính sách bằng lời và bảng trường hợp** trước khi viết code.

### 7.2. So sánh dây chuyền và đánh giá một lần

Python hỗ trợ so sánh dây chuyền:

~~~python
age = 20
assert 18 <= age < 65
~~~

Biểu thức trên có ý nghĩa chân trị tương ứng `18 <= age and age < 65`, nhưng trong **so sánh dây chuyền**, toán hạng ở giữa được đánh giá một lần và các phép so sánh được thực hiện theo quy tắc của ngôn ngữ. Nếu toán hạng ở giữa là một hàm có tác dụng phụ, việc viết lại thành hai lần gọi hàm có thể thay đổi hành vi:

~~~python
counter = 0

def next_number() -> int:
    global counter
    counter += 1
    return counter


result = 0 < next_number() < 3
assert result is True
assert counter == 1
~~~

Khi đánh giá điều kiện, nên tách phép tính có trạng thái ra biến trung gian nếu muốn kết quả và thứ tự rõ ràng.

### 7.3. So sánh bằng, đồng nhất và kiểu dữ liệu

Trong Python:

- `==` thường dùng để hỏi **hai giá trị có được coi là bằng nhau** theo định nghĩa của kiểu không.
- `is` hỏi **hai tham chiếu có trỏ đến cùng đối tượng** không.
- `is None` là cách phù hợp để kiểm tra sentinel `None`.

~~~python
a = [1, 2]
b = [1, 2]
assert a == b       # Giá trị danh sách bằng nhau.
assert a is not b   # Hai đối tượng khác nhau.

x = None
assert x is None
~~~

**Không dùng `is` thay `==` cho số hoặc chuỗi** chỉ vì một số ví dụ nhỏ dường như cho cùng kết quả; việc tái sử dụng đối tượng là đặc điểm triển khai, không phải hợp đồng bình đẳng giá trị.

Ngược lại, `==` có thể được **định nghĩa lại bởi kiểu** hoặc áp dụng các quy tắc ép kiểu. So sánh chuỗi còn phụ thuộc mã hóa, chuẩn hóa Unicode và, trong cơ sở dữ liệu, quy tắc đối chiếu `collation`. Bởi vậy dấu bằng trong code phải được hiểu theo kiểu dữ liệu, không tự động trùng quan hệ “bằng nhau” đang nói trong đặc tả toán học.

## 8. Dấu phẩy động và NaN: điều kiện không đơn giản như thứ tự số thực

### 8.1. Biểu diễn xấp xỉ dẫn đến so sánh bất ngờ

Máy tính thường lưu các số thực dạng dấu phẩy động hữu hạn. Một số giá trị thập phân không có biểu diễn nhị phân hữu hạn:

~~~python
assert (0.1 + 0.2) != 0.3
~~~

Đây là hệ quả của phép tính trên **giá trị xấp xỉ trong máy**, không có nghĩa phép cộng toán học \(0{,}1+0{,}2=0{,}3\) sai. Khi so sánh kết quả đo hoặc tính toán số học, có thể dùng `math.isclose` với dung sai được chọn theo yêu cầu:

~~~python
import math

assert math.isclose(0.1 + 0.2, 0.3, rel_tol=1e-9, abs_tol=0.0)
~~~

Dung sai không nên được chọn tùy tiện; với giá trị gần 0, `abs_tol` có thể quan trọng. Với tiền tệ hoặc số lượng cần chính xác tuyệt đối, nên chọn kiểu số và quy tắc làm tròn phù hợp thay vì coi mọi phép so sánh gần đúng là hợp lệ.

### 8.2. NaN phá nhiều suy luận về thứ tự

`NaN` (Not a Number) là một giá trị đặc biệt trong dấu phẩy động, không phải một số thực thông thường. Theo so sánh IEEE 754 thường dùng trong Python, NaN **không bằng chính nó** và những so sánh có thứ tự với NaN đều trả False:

~~~python
import math

x = float("nan")
assert math.isnan(x)
assert (x == x) is False
assert (x < 10) is False
assert (x <= 10) is False
assert (x > 10) is False
assert (x >= 10) is False
assert (x != 10) is True
~~~

Vì thế hai biểu thức sau **khác nhau** khi `x` là NaN:

~~~python
limit = 10
assert not (x <= limit)  # True khi x là NaN.
assert (x > limit) is False
~~~

Trong toán học, với **số thực được sắp thứ tự toàn phần**, phủ định \(x\le a\) có thể chuyển thành \(x>a\). Với tập giá trị dấu phẩy động chứa NaN, giả định ấy không còn đúng. Đây là ví dụ một phép biến đổi cần **tiền điều kiện về miền dữ liệu**.

Khi nhận số từ cảm biến, mô hình dữ liệu hoặc thư viện tính toán, nếu NaN không hợp lệ thì phải kiểm tra:

~~~python
def is_acceptable_temperature(value: float) -> bool:
    return math.isfinite(value) and (-40.0 <= value <= 85.0)
~~~

`math.isfinite` loại cả NaN và vô cực. Không nên dùng `if value:` để kiểm tra số “hợp lệ”: NaN có truthiness là True trong Python.

## 9. SQL và logic ba giá trị: TRUE, FALSE, UNKNOWN

### 9.1. `NULL` biểu diễn điều gì?

Trong SQL, `NULL` thường biểu thị **thiếu giá trị hoặc chưa xác định**, không đồng nghĩa với số 0, chuỗi rỗng hay Boolean `FALSE`. Đối với những phép so sánh thông thường như `=`, `<` hoặc `<>`, nếu có `NULL` thì kết quả có thể là **UNKNOWN**, tức giá trị chân lý thứ ba trong logic SQL.

Giả sử bảng `books` có cột `rating`, một số sách chưa được chấm điểm:

~~~sql
SELECT title, rating
FROM books
WHERE rating >= 4;
~~~

Hàng có `rating = NULL` làm biểu thức `rating >= 4` có giá trị **UNKNOWN**. Mệnh đề `WHERE` chỉ giữ những hàng có điều kiện được đánh giá là **TRUE**; hàng FALSE và UNKNOWN đều không xuất hiện.

Tương tự, câu `WHERE rating < 4` cũng **không lấy những hàng NULL**. Nếu muốn lấy sách chưa có điểm, phải viết rõ:

~~~sql
SELECT title, rating
FROM books
WHERE rating < 4 OR rating IS NULL;
~~~

Tránh viết `rating = NULL` hoặc `rating <> NULL`: trong SQL thông thường, các phép so sánh đó không phải cách kiểm tra NULL. Sử dụng **`IS NULL`** hoặc **`IS NOT NULL`**.

### 9.2. Bảng chân trị ba giá trị

Ký hiệu `U` cho UNKNOWN. Các bảng dưới minh họa **NOT**, **AND** và **OR** theo logic ba giá trị phổ biến của SQL.

| P | NOT P |
| --- | --- |
| T | F |
| F | T |
| U | U |

| P | Q | P AND Q | P OR Q |
| --- | --- | --- | --- |
| T | T | T | T |
| T | F | F | T |
| T | U | U | T |
| F | T | F | T |
| F | F | F | F |
| F | U | F | U |
| U | T | U | T |
| U | F | F | U |
| U | U | U | U |

Một số quy tắc vẫn giữ trong logic SQL ba giá trị, chẳng hạn **De Morgan** với các toán tử chân lý AND/OR/NOT trên T, F, U. Nhưng một số đồng nhất thức chỉ chắc chắn trong logic hai giá trị **không còn đúng**:

\[
P\lor\neg P \neq \text{luôn TRUE}
\]

vì nếu P là UNKNOWN thì cả `P` và `NOT P` đều UNKNOWN, nên `P OR NOT P` cũng UNKNOWN. Tương tự, `P AND NOT P` có thể UNKNOWN thay vì luôn FALSE.

**Lưu ý quan trọng:** những quy tắc liên quan phép so sánh như `NOT (rating <= 4)` và `rating > 4` cần xem cách SQL xử lý NULL. Với NULL, cả hai điều kiện có giá trị UNKNOWN, nhưng khi đưa vào những cấu trúc khác hoặc mong muốn lọc NULL, không thể thay thế bằng suy luận “mọi hàng đều hoặc <= 4 hoặc > 4”. Hãy đặc tả rõ trường hợp thiếu dữ liệu.

### 9.3. Tại sao `NOT IN` có thể bất ngờ?

Một câu SQL như:

~~~sql
SELECT id
FROM books
WHERE id NOT IN (SELECT book_id FROM loans);
~~~

có thể cho kết quả bất ngờ nếu truy vấn con trả một giá trị **NULL**. `NOT IN` tương đương phủ định của chuỗi so sánh thuộc tập; NULL có thể khiến kết quả trở thành UNKNOWN ngay cả khi không có giá trị nào bằng id đang xét. Nếu cần tìm sách chưa có lượt mượn, có thể dùng một dạng **`NOT EXISTS`** có ràng buộc liên kết đúng:

~~~sql
SELECT b.id
FROM books AS b
WHERE NOT EXISTS (
    SELECT 1
    FROM loans AS l
    WHERE l.book_id = b.id
);
~~~

Ý nghĩa cụ thể vẫn phụ thuộc mô hình bảng và ràng buộc khóa ngoại; ví dụ này nhằm minh họa **phải tính đến NULL và ngữ nghĩa SQL**, không phải nói một dạng truy vấn luôn tối ưu hơn về hiệu năng.

### 9.4. `None` trong Python và `NULL` trong SQL không cùng một phép toán

Trong Python, `None` là một đối tượng singleton; `x is None` trả Boolean. Một phép so sánh `None < 4` trong Python 3 gây `TypeError`, trong khi `NULL < 4` trong SQL là UNKNOWN. `if None:` được xem là falsy, nhưng SQL **không tự coi NULL là FALSE trong mọi biểu thức logic**.

Khi chuyển dữ liệu giữa API Python và cơ sở dữ liệu, cần kiểm tra rõ các quy tắc:

- JSON `null` có được ánh xạ thành `None` không?
- Cột có cho phép SQL `NULL` hay phải `NOT NULL`?
- Giá trị thiếu có nghĩa là chưa biết, không áp dụng, chưa nhập, hay bị từ chối?
- Câu truy vấn cần **loại** hay **bao gồm** bản ghi thiếu dữ liệu?

Đây là khác biệt giữa **giá trị có nghĩa trong miền bài toán** và **cách một môi trường tính toán diễn giải điều kiện**.

## 10. Lượng từ, tập hợp và `all`/`any`

### 10.1. “Mọi”, “tồn tại” khác nhau

Hai phép lượng từ phổ biến:

- \(\forall x\in S:\ P(x)\) — **mọi** phần tử x trong tập S đều thỏa P.
- \(\exists x\in S:\ P(x)\) — **tồn tại ít nhất một** phần tử x trong S thỏa P.

Ví dụ, với danh sách điểm thi:

~~~python
scores = [7, 8, 9]
all_pass = all(score >= 5 for score in scores)
any_perfect = any(score == 10 for score in scores)

assert all_pass is True
assert any_perfect is False
~~~

`all` tương ứng lượng từ “mọi”, `any` tương ứng lượng từ “tồn tại” **trên dãy các phần tử thực sự được duyệt**, với quy tắc truthiness của Python. Cần lưu ý dãy có thể được tạo bởi generator có side effect hoặc ném lỗi, và hai hàm đều **dừng sớm** khi đủ quyết định kết quả.

### 10.2. Chân lý rỗng (vacuous truth)

~~~python
assert all([]) is True
assert any([]) is False
~~~

Trong logic tập hợp cổ điển, \(\forall x\in\varnothing, P(x)\) đúng vì **không tồn tại phản ví dụ**; \(\exists x\in\varnothing, P(x)\) sai vì không có phần tử chứng minh tồn tại.

Điều này rất hữu ích trong toán học và API tổng quát, nhưng có thể **không đúng với mục đích nghiệp vụ**. Ví dụ “Tất cả đáp án đều đúng” nếu học viên chưa trả lời câu nào thì có thể phải trả **chưa hoàn thành**, thay vì đạt điểm tối đa.

~~~python
def passed_all_questions(answers: list[bool]) -> bool:
    return bool(answers) and all(answers)


assert passed_all_questions([]) is False
assert passed_all_questions([True, True]) is True
~~~

Ở đây `bool(answers)` là một **điều kiện nghiệp vụ bổ sung**: phải có ít nhất một câu trả lời. Bản thân `all([]) == True` không phải lỗi của ngôn ngữ.

### 10.3. Phủ định của lượng từ

Trong logic cổ điển:

\[
\neg(\forall x\in S,\ P(x))
\equiv
\exists x\in S,\ \neg P(x),
\]

\[
\neg(\exists x\in S,\ P(x))
\equiv
\forall x\in S,\ \neg P(x).
\]

Với vị từ thuần trả về bool và dãy hữu hạn:

~~~python
numbers = [2, 4, 5]

not_all_even = not all(x % 2 == 0 for x in numbers)
exists_odd = any(x % 2 != 0 for x in numbers)
assert not_all_even == exists_odd

none_negative = not any(x < 0 for x in numbers)
all_nonnegative = all(x >= 0 for x in numbers)
assert none_negative == all_nonnegative
~~~

Điều kiện “mọi giá trị đều không âm” cần phân biệt với “không tồn tại giá trị âm” khi miền dữ liệu có NaN: `not (x < 0)` có thể True cho NaN, trong khi `x >= 0` lại False. Phép chuyển đổi từ phủ định so sánh sang so sánh đối ngẫu chỉ đúng khi **miền dữ liệu thỏa các giả định về quan hệ thứ tự**.

### 10.4. Dãy hữu hạn, vô hạn và khả năng kết thúc

Logic có thể phát biểu \(\forall x\in\mathbb{N}, P(x)\), nhưng chương trình không thể nói chung **duyệt hết mọi số tự nhiên** để quyết định lượng từ ấy. Với tập hữu hạn, `all` có thể hoàn tất; với một generator vô hạn mà không có phản ví dụ, `all` sẽ không kết thúc.

Nếu cần xác nhận một tính chất trên tập vô hạn, thường phải dùng **chứng minh**, hoặc phương pháp quyết định có điều kiện trong một lý thuyết phù hợp, thay vì vét cạn. Đây là khác biệt nền tảng giữa **diễn đạt logic** và **một phép tính có tài nguyên hữu hạn**.

## 11. Điều kiện và những phép toán chỉ đúng trên miền xác định

### 11.1. Tránh chia cho 0 bằng tiền điều kiện

Trong toán học, biểu thức \(1/x\) không xác định tại \(x=0\) trên số thực. Trong Python, phép chia cho 0 ném `ZeroDivisionError`.

~~~python
def is_reciprocal_small(x: float) -> bool:
    return x != 0.0 and abs(1.0 / x) < 10.0


assert is_reciprocal_small(0.0) is False
~~~

Nhờ short-circuit, phép chia chỉ được thực hiện khi `x != 0.0`. Tuy vậy, hàm trên chưa phải bộ kiểm tra số thực hữu hạn đầy đủ: với NaN hoặc vô cực, kết quả phải được đặc tả thêm nếu bài toán không cho phép các giá trị đó.

### 11.2. Tiền điều kiện, hậu điều kiện và bất biến

Một **hợp đồng hàm** có thể được diễn đạt:

- **Tiền điều kiện (precondition):** điều kiện cần trước khi gọi hàm.
- **Hậu điều kiện (postcondition):** điều được bảo đảm sau khi hàm hoàn tất bình thường.
- **Bất biến (invariant):** điều kiện phải được duy trì ở các điểm xác định, chẳng hạn sau mỗi vòng lặp.

Ví dụ hàm tìm giá trị lớn nhất:

~~~python
def maximum(values: list[int]) -> int:
    if not values:
        raise ValueError("Danh sách phải không rỗng")

    best = values[0]
    for value in values[1:]:
        if value > best:
            best = value
    return best
~~~

**Tiền điều kiện sau khi qua kiểm tra:** danh sách không rỗng. **Bất biến vòng lặp:** sau khi xử lý k phần tử, `best` bằng giá trị lớn nhất trong k phần tử ấy. **Hậu điều kiện:** kết quả là một phần tử của đầu vào và không nhỏ hơn phần tử nào khác. Nếu chỉ viết `if value > best` mà không làm rõ miền dữ liệu, kết quả có thể khác kỳ vọng khi danh sách chứa giá trị không so sánh được hoặc NaN.

### 11.3. Biểu thức thuần và khả năng thay thế

Một biểu thức **thuần (pure)** không tạo tác dụng phụ quan sát được và với cùng đầu vào/những phụ thuộc cố định, luôn trả cùng kết quả. Những biểu thức như vậy dễ được thay thế bằng biểu thức tương đương hoặc đưa ra biến trung gian.

Ngược lại, `fetch_balance()` đọc cơ sở dữ liệu, `datetime.now()` đọc đồng hồ, `random.random()` lấy ngẫu nhiên và `withdraw_money()` thay đổi trạng thái đều có những yếu tố **thời gian, ngẫu nhiên, I/O hoặc side effect**. Không thể coi hai lần gọi là cùng một giá trị chỉ vì tên hàm giống nhau.

Ví dụ:

~~~python
# Hai lần đọc có thể nhận hai trạng thái khác nhau:
# if fetch_stock() > 0 and fetch_stock() <= 5: ...

# Nếu cần lập luận trên cùng một ảnh chụp trạng thái:
# stock = fetch_stock()
# if 0 < stock <= 5: ...
~~~

Ghi vào biến giúp dùng **cùng kết quả đọc** trong một lần đánh giá, nhưng chưa bảo đảm dữ liệu **vẫn không đổi** khi thao tác cập nhật xảy ra sau đó. Vấn đề đồng thời đòi hỏi cơ chế bổ sung ở hệ thống lưu trữ.

## 12. Từ điều kiện logic đến tính đúng trong hệ thống đồng thời

### 12.1. Lỗi kiểm tra trước, sử dụng sau (TOCTOU)

Xét hệ thống bán vé. Quy tắc nghiệp vụ là: **chỉ bán vé khi số chỗ còn lại lớn hơn 0**. Một đoạn mã có vẻ hợp lý:

~~~python
# Pseudocode: ví dụ cố ý chưa an toàn trong môi trường đồng thời.
remaining = database.get_remaining(seat_type)
if remaining > 0:
    database.set_remaining(seat_type, remaining - 1)
    database.create_booking(customer_id, seat_type)
~~~

Nếu hai yêu cầu chạy đồng thời và cùng đọc `remaining = 1`, cả hai có thể quyết định “được phép bán”; chúng cũng có thể cùng ghi `remaining = 0` và tạo hai đặt chỗ cho một chỗ. **Tại thời điểm từng lần kiểm tra, `remaining > 0` đều đúng**, nhưng việc kiểm tra và cập nhật không diễn ra như một thao tác không thể xen kẽ.

Đây là lỗi **time-of-check to time-of-use (TOCTOU)**. Không thể khắc phục chỉ bằng cách thêm một điều kiện Boolean hoặc đọc lại nhiều lần mà không có bảo đảm phối hợp.

### 12.2. Đưa bất biến vào thao tác nguyên tử hoặc giao dịch

Ở một cơ sở dữ liệu quan hệ, có thể thiết kế cập nhật có điều kiện:

~~~sql
UPDATE seat_inventory
SET remaining = remaining - 1
WHERE seat_type = :seat_type
  AND remaining > 0;
~~~

Ứng dụng phải kiểm tra **số hàng thực sự được cập nhật**, xử lý trường hợp không còn chỗ và thiết kế việc tạo booking trong **cùng giao dịch phù hợp**, để hai thao tác tạo đặt chỗ và giảm tồn không bị tách rời khi gặp lỗi. Cú pháp `:seat_type` minh họa tham số truy vấn; cách bind tham số cụ thể phụ thuộc driver.

Nên có ràng buộc dữ liệu như `CHECK (remaining >= 0)` khi hệ quản trị hỗ trợ và ràng buộc này phù hợp mô hình. Khả năng bảo đảm an toàn đồng thời còn phụ thuộc hệ quản trị, isolation level, khóa và chiến lược truy cập; không thể suy ra một câu SQL đơn lẻ giải quyết mọi dạng cạnh tranh.

**Bài học:** phép logic cho biết **điều kiện cần đúng ở một trạng thái**; tính đúng hệ thống còn đòi hỏi trạng thái ấy được giữ nhất quán qua những thao tác, thời điểm và tiến trình khác nhau.

### 12.3. Điều kiện nghiệp vụ và điều kiện bảo mật

Một yêu cầu “chỉ người sở hữu hoặc quản trị viên được xem tài liệu” cần trả lời rõ:

- Người dùng đã **được xác thực** hay chưa?
- Tài khoản có **hoạt động** không?
- Quyền admin có áp dụng trong **phạm vi/tenant** này không?
- Quan hệ sở hữu được lấy từ **dữ liệu đáng tin** hay từ tham số do người dùng gửi?
- Có phân biệt **không tồn tại**, **không có quyền**, **trạng thái chưa biết** không?

Nếu dùng một điều kiện đúng về mặt toán nhưng dữ liệu đầu vào có thể bị giả mạo, chính sách vẫn không được bảo vệ. Ví dụ `request.user_id == document.owner_id` không phải bằng chứng sở hữu nếu `request.user_id` là chuỗi do người dùng tự khai thay vì danh tính đã được xác thực.

Trong xử lý quyền, nên có mặc định **từ chối khi thiếu dữ liệu cần thiết**, rồi cho phép khi các điều kiện chính sách đã được kiểm tra. Điều này khác với phép suy luận logic thuần: chính sách phải quyết định hành vi khi thông tin chưa đủ, quá thời hạn, hoặc dịch vụ xác thực gặp lỗi.

## 13. Ví dụ đầy đủ: chuyển chính sách thành biểu thức kiểm thử được

### 13.1. Viết chính sách bằng lời

Giả sử hệ thống tài liệu nội bộ có quy tắc:

> Một người dùng được đọc tài liệu **khi và chỉ khi** người dùng đã được xác thực ở tầng tin cậy, tài khoản **đang hoạt động**, tài liệu tồn tại, và người dùng **là quản trị viên trong đúng phạm vi** hoặc **là chủ sở hữu tài liệu**.

Trong ví dụ nhỏ dưới đây, giả định `User` đã được tạo bởi tầng xác thực tin cậy; thuộc tính `is_admin` đã được kiểm tra là có hiệu lực đối với tài liệu đang xét. Không dùng trường do khách hàng tùy ý gửi để tự khai quyền admin.

Ký hiệu:

- \(A\): tài khoản hoạt động.
- \(M\): có quyền admin phù hợp.
- \(O\): là chủ sở hữu tài liệu.
- \(E\): người dùng và tài liệu tồn tại, đã qua xác thực/phạm vi tin cậy.

Khi đó quy tắc cấp quyền là:

\[
\operatorname{allow}\;\leftrightarrow\;E\land A\land(M\lor O).
\]

Đây là chính sách **admin cũng cần active**. Nó khác với \(E\land(M\lor(A\land O))\), vốn có thể cấp quyền cho admin không hoạt động.

### 13.2. Hiện thực có tiền điều kiện và ngoặc rõ

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class User:
    id: int
    active: bool
    is_admin: bool


@dataclass(frozen=True)
class Document:
    owner_id: int


def can_read(user: User | None, doc: Document | None) -> bool:
    if user is None or doc is None:
        return False

    is_owner = user.id == doc.owner_id
    return user.active and (user.is_admin or is_owner)


assert can_read(User(1, True, False), Document(1)) is True
assert can_read(User(1, False, True), Document(2)) is False
assert can_read(User(1, True, False), Document(2)) is False
assert can_read(None, Document(1)) is False
~~~

Hàm trả bool vì tất cả các thành phần logic đều là bool, có điều kiện loại `None` tường minh và ngoặc nhóm thể hiện chính sách. Lớp `User`/`Document` minh họa một mô hình tin cậy đã được chuẩn hóa; trong sản phẩm thật, quyền truy cập có thể còn phụ thuộc tenant, loại tài liệu, tình trạng bị thu hồi, hạn truy cập, vai trò tổ chức và các ràng buộc khác.

### 13.3. Tạo bảng quyết định

Khi E đúng, ba biến A, M, O có \(2^3=8\) tổ hợp:

| Active A | Admin M | Owner O | `A and (M or O)` | Cho xem? |
| --- | --- | --- | --- | --- |
| F | F | F | F | Không |
| F | F | T | F | Không |
| F | T | F | F | Không |
| F | T | T | F | Không |
| T | F | F | F | Không |
| T | F | T | T | Có |
| T | T | F | T | Có |
| T | T | T | T | Có |

Có thể kiểm tra tất cả tổ hợp một cách hệ thống:

~~~python
from itertools import product

for active, is_admin, is_owner in product((False, True), repeat=3):
    owner_id = 7 if is_owner else 8
    user = User(id=7, active=active, is_admin=is_admin)
    doc = Document(owner_id=owner_id)

    expected = active and (is_admin or is_owner)
    assert can_read(user, doc) == expected
~~~

Đoạn kiểm thử này hữu ích để kiểm tra sự nhất quán giữa **mô tả logic** và **hàm code**. Tuy nhiên, vì `expected` dùng lại cùng biểu thức chính sách, nó **không thể tự chứng minh rằng chính sách đã được diễn giải đúng từ yêu cầu kinh doanh**. Bảng quyết định, thảo luận với người xác định yêu cầu và ca kiểm thử độc lập vẫn cần thiết.

### 13.4. Tìm lỗi bằng trường hợp phân biệt

Giả sử ai đó viết nhầm:

~~~python
def incorrect_rule(active: bool, admin: bool, owner: bool) -> bool:
    return admin or (owner and active)
~~~

Chỉ cần thử `active=False, admin=True, owner=False` là tìm thấy phản ví dụ: quy tắc sai trả True trong khi chính sách yêu cầu False. Thử tất cả 8 tổ hợp giúp phát hiện lỗi dấu ngoặc nhanh và rẻ, nhưng ở hệ thống có nhiều điều kiện, số tổ hợp tăng theo **hàm mũ \(2^n\)**. Khi đó cần chọn kiểm thử biên, kết hợp, thuộc tính hoặc phương pháp phân tích điều kiện phù hợp với mức rủi ro.

## 14. Kiểm thử, chứng minh và cách kiểm tra biểu thức điều kiện

### 14.1. Các cấp kiểm tra khác nhau

| Cách kiểm tra | Trả lời câu hỏi | Giới hạn |
| --- | --- | --- |
| Bảng chân trị | Từng tổ hợp Boolean thuần cho kết quả gì? | Không phản ánh dữ liệu thiếu, I/O, side effect nếu không mô hình hóa |
| Kiểm thử đơn vị | Hàm chạy đúng trên các đầu vào đã chọn? | Không bao phủ mọi đầu vào vô hạn |
| Kiểm thử thuộc tính | Một tính chất có giữ với nhiều dữ liệu sinh ra? | Phụ thuộc bộ sinh và oracle; không thay thế chứng minh |
| Kiểm thử tích hợp | Điều kiện có đúng khi tương tác với DB/API? | Phụ thuộc môi trường và tình huống chạy |
| Kiểm thử đồng thời | Có race, giao dịch lỗi hoặc hành vi không xác định theo lịch chạy? | Khó khám phá mọi lịch xen kẽ chỉ bằng thử nghiệm |
| Chứng minh logic | Tính chất có đúng trong mọi trạng thái của mô hình? | Phụ thuộc giả định và tính đúng của mô hình |
| Review đặc tả | Biểu thức có thực sự là chính sách mong muốn? | Cần người hiểu nghiệp vụ xác nhận |

Với logic thuần có n biến Boolean, bảng chân trị cần tối đa **\(2^n\)** hàng. Với điều kiện đơn giản, xét toàn bộ tổ hợp thường khả thi; với hệ thống thật có dữ liệu số, trạng thái, thời gian và lỗi mạng, phải bổ sung mô hình hóa và kiểm thử có chọn lọc.

### 14.2. Các trường hợp biên phải xét

Với điều kiện `minimum <= x <= maximum`, nên thử:

- `x` nhỏ hơn `minimum`.
- `x == minimum`.
- `x` nằm giữa.
- `x == maximum`.
- `x` lớn hơn `maximum`.
- Giá trị rỗng hoặc kiểu sai nếu giao diện nhận đầu vào không tin cậy.
- `NaN`, vô cực hoặc giá trị tràn kiểu nếu miền kỹ thuật có thể chứa chúng.

Ví dụ lỗi “off-by-one”: yêu cầu độ tuổi từ 18 **đến hết** 60 khác với từ 18 **đến dưới** 60; cần chọn `<= 60` hay `< 60` theo đặc tả. Trong bài toán thời gian, điều kiện khoảng **[start, end)** còn có lợi khi ghép những khoảng liên tiếp mà không bị chồng mốc, nhưng cách đóng/mở mốc phải được quy định thống nhất.

### 14.3. Tránh điều kiện quá dài hoặc phủ định lồng nhau

Hai biểu thức sau có thể cùng ý nghĩa đối với dữ liệu Boolean thuần:

~~~python
def should_send_notice(active: bool, subscribed: bool, blocked: bool) -> bool:
    return active and subscribed and not blocked


def should_send_notice_alt(
    active: bool, subscribed: bool, blocked: bool
) -> bool:
    return not (not active or not subscribed or blocked)
~~~

Với biểu thức thực tế dài, có thể đặt tên cho những vị từ rõ nghĩa:

~~~python
can_contact = active and not blocked
wants_notice = subscribed
should_send = can_contact and wants_notice
~~~

Tên biến cần thể hiện **chính sách thật**; không nên dùng tên `valid` hay `ok` chung chung khi thực chất đang hỏi “đã xác thực”, “đã được phép” hoặc “đã duyệt”.

### 14.4. Khi kiểm chứng, coi dữ liệu đầu vào là có thể sai

Một biểu thức logic được viết đúng nhưng nhận đầu vào không hợp lệ vẫn có thể sai về nghiệp vụ. Với dữ liệu từ HTTP:

- Dùng parser và schema để kiểm tra kiểu trước, tránh so sánh số với chuỗi.
- Xác minh danh tính từ phiên/token đã được kiểm tra, không lấy quyền chỉ từ tham số khách hàng.
- Với cơ sở dữ liệu, dùng **truy vấn có tham số** thay vì ghép trực tiếp đầu vào vào SQL.
- Khi thất bại xác thực hoặc thiếu thông tin quan trọng, xử lý theo chính sách tường minh, thường **không cấp quyền**.
- Không chỉ kiểm tra điều kiện trên máy khách; máy chủ cần kiểm tra quyền và trạng thái cần thiết ngay khi xử lý nghiệp vụ.

**Logic đúng là điều kiện cần cho quyết định đúng, nhưng chưa đủ nếu biểu diễn dữ liệu, nguồn tin cậy hoặc thời điểm sử dụng không đúng.**

## 15. Những ngộ nhận làm biểu thức điều kiện dễ sai

| Ngộ nhận | Thực tế cần nhớ | Cách tự kiểm tra |
| --- | --- | --- |
| “`if P:` giống hệt \(P\to Q\).” | `if` điều khiển hành động; kéo theo là một mệnh đề có giá trị chân lý. | Viết rõ hậu điều kiện và hành vi nếu hành động thất bại. |
| “`and`/`or` luôn trả bool.” | Trong Python và JavaScript, toán tử có thể trả chính một toán hạng. | Kiểm tra kiểu kết quả và truthiness. |
| “Đổi thứ tự hai điều kiện `and` không ảnh hưởng gì.” | Short-circuit, lỗi, tác dụng phụ hoặc trạng thái có thể làm thay đổi hành vi. | Thử đầu vào rỗng và hàm có side effect. |
| “Một chuỗi `'False'` có nghĩa là False.” | Chuỗi không rỗng là truthy trong Python. | Parse/validate kiểu dữ liệu từ đầu vào. |
| “`None` và 0 đều falsy nên tương đương.” | Chúng có ý nghĩa nghiệp vụ khác nhau. | Thử riêng thiếu dữ liệu, số 0, chuỗi rỗng. |
| “Trong mọi ngôn ngữ, mảng rỗng falsy.” | Python `[]` falsy, JavaScript `[]` truthy. | Đọc quy tắc kiểu và ngôn ngữ cụ thể. |
| “`==` trong code luôn là quan hệ bằng nhau toán học.” | Có ép kiểu, kiểu tự định nghĩa, NaN, so sánh Unicode/collation. | Kiểm tra miền và định nghĩa so sánh. |
| “`not (x <= a)` luôn là `x > a`.” | Sai với NaN trong dấu phẩy động thông thường. | Thử NaN; xác định miền số hữu hạn. |
| “Mọi giá trị trong SQL đều TRUE/FALSE.” | Phép so sánh chứa NULL có thể là UNKNOWN. | Dùng bảng chân trị SQL, `IS NULL`. |
| “`NOT IN` luôn đúng với danh sách có NULL.” | NULL trong tập giá trị có thể khiến kết quả UNKNOWN. | Xét `NOT EXISTS` với ngữ nghĩa phù hợp. |
| “`all([]) == True` là lỗi.” | Đúng theo ý nghĩa lượng từ với tập rỗng. | Nếu nghiệp vụ cần ít nhất một phần tử, thêm điều kiện. |
| “Đọc trạng thái rồi `if` là đủ để chống tranh chấp.” | Trạng thái có thể đổi trước khi cập nhật. | Dùng cập nhật có điều kiện, giao dịch và ràng buộc. |
| “Bảng chân trị đủ chứng minh hệ thống phân quyền an toàn.” | Còn dữ liệu giả mạo, trạng thái, đồng thời và xác thực. | Thêm kiểm thử tích hợp và phân tích ranh giới tin cậy. |

## 16. Bài tập thực hành và gợi ý đáp án

### Bài 1. Lập bảng chân trị cho một chính sách

**Đề:** Với ba biến Boolean `logged_in`, `active`, `has_permission`, hãy lập bảng tất cả các tổ hợp và xác định kết quả của:

\[
\text{allow} = \text{logged\_in}\land\text{active}\land\text{has\_permission}.
\]

Sau đó thử viết một biểu thức dùng phủ định để kiểm tra **từ chối**:

\[
\text{deny}\equiv
\neg\text{logged\_in}\lor
\neg\text{active}\lor
\neg\text{has\_permission}.
\]

**Gợi ý:** có \(2^3=8\) tổ hợp. `allow` chỉ đúng khi cả ba biến đều True; với mọi tổ hợp còn lại, `deny` đúng. Phép De Morgan đảm bảo `deny == not allow` trong logic hai giá trị. Trong một hệ thống có trạng thái xác thực “chưa biết”, cần định nghĩa rõ cách xử lý trước khi ép thành Boolean.

### Bài 2. Tìm lỗi do short-circuit và thứ tự tính toán

Cho đoạn mã:

~~~python
def second_is_odd(items: list[int]) -> bool:
    return items[1] % 2 == 1 and len(items) >= 2
~~~

**Yêu cầu:** xác định đầu vào làm hàm ném lỗi và viết lại an toàn.

**Gợi ý đáp án:**

~~~python
def second_is_odd(items: list[int]) -> bool:
    return len(items) >= 2 and items[1] % 2 == 1


assert second_is_odd([]) is False
assert second_is_odd([1]) is False
assert second_is_odd([1, 3]) is True
~~~

Điều kiện `len(items) >= 2` phải được đánh giá trước. Đây không chỉ là “đổi hai vế và”: nó xác lập tiền điều kiện để truy cập `items[1]` hợp lệ.

### Bài 3. Tìm phản ví dụ cho phép đổi biểu thức

Xét khẳng định: “Với mọi giá trị `x` kiểu float, `not (x <= 100.0)` tương đương `x > 100.0`.”

**Gợi ý:** chọn `x = float("nan")`. Khi đó `x <= 100.0` là False, `not (x <= 100.0)` là True, còn `x > 100.0` là False. Nếu miền x chỉ gồm các số thực hữu hạn được so sánh theo thứ tự thích hợp, phép biến đổi tương ứng mới có căn cứ.

### Bài 4. Phân biệt rỗng, thiếu và giá trị không

Một API nhận `quantity` có thể là `None` hoặc số nguyên không âm. Hãy viết hàm trả chuỗi:

- `None` → “Chưa cung cấp số lượng”.
- `0` → “Không đặt món nào”.
- Số nguyên dương → “Đã đặt N món”.
- Số nguyên âm hoặc kiểu khác → lỗi dữ liệu.

**Gợi ý đáp án:**

~~~python
def describe_quantity(quantity: int | None) -> str:
    if quantity is None:
        return "Chưa cung cấp số lượng"
    if type(quantity) is not int or quantity < 0:
        raise ValueError("Số lượng phải là số nguyên không âm")
    if quantity == 0:
        return "Không đặt món nào"
    return f"Đã đặt {quantity} món"
~~~

Ở đây dùng `type(quantity) is int` để **không chấp nhận bool** như một số lượng, vì trong Python `bool` kế thừa từ `int` và `isinstance(True, int)` trả True. Việc một kiểu có được chấp nhận hay không phải thuộc **schema nghiệp vụ**, không nên mặc định từ hệ phân cấp kiểu.

### Bài 5. Dự đoán kết quả SQL có NULL

Bảng `scores` có các giá trị `score`: 8, 4 và NULL. Hãy dự đoán số hàng của ba truy vấn:

~~~sql
SELECT * FROM scores WHERE score >= 5;
SELECT * FROM scores WHERE score < 5;
SELECT * FROM scores WHERE score IS NULL;
~~~

**Gợi ý:** mỗi truy vấn trả **một hàng** nếu ba dòng đã nêu là toàn bộ dữ liệu. Hàng 8 thỏa `>=5`; hàng 4 thỏa `<5`; hàng NULL chỉ thỏa `IS NULL`. Dòng NULL không được lấy bởi một trong hai phép so sánh, vì `NULL >= 5` và `NULL < 5` đều có kết quả UNKNOWN.

### Bài 6. Lượng từ và tập rỗng

Cho danh sách `submission_results` gồm các giá trị Boolean. Viết hai chính sách:

1. **Mọi kết quả đã có đều đúng**, cho phép danh sách rỗng.
2. **Có ít nhất một kết quả và tất cả đều đúng**.

**Gợi ý:** chính sách (1) dùng `all(submission_results)`; chính sách (2) dùng `bool(submission_results) and all(submission_results)`. Hãy thử `[]`, `[True]`, `[False]`, `[True, False]` và giải thích vì sao kết quả khác ở danh sách rỗng.

### Bài 7. Ràng buộc điều kiện trong hệ thống đồng thời

Một hệ thống chỉ có một vé cuối cùng. Hai yêu cầu đặt vé chạy song song và cùng gọi `get_remaining()`. Hãy mô tả trình tự gây ra **hai bản ghi đặt vé**, dù mỗi lần kiểm tra đều thấy `remaining > 0`.

**Gợi ý:** cả hai đọc 1, đều qua `if`, cả hai đều cập nhật/ghi booking. Đề xuất một giao dịch có điều kiện giảm tồn, kiểm tra số hàng cập nhật, tạo booking cùng giao dịch và có ràng buộc dữ liệu phù hợp. Nêu rằng chỉ bổ sung `if` thứ hai ở tầng ứng dụng không tự tạo tính nguyên tử.

### Bài 8. Viết chính sách phân quyền có thể kiểm thử

Hệ thống đặt điều kiện: người dùng phải **đã xác thực**, **hoạt động**, đồng thời là **chủ tài liệu** hoặc có **vai trò admin trong phạm vi tài liệu**. Hãy:

1. Viết biểu thức logic với ngoặc nhóm.
2. Lập bảng quyết định cho các biến hoạt động, chủ tài liệu, admin khi xác thực đã được bảo đảm.
3. Tìm một trường hợp chứng minh `admin or (owner and active)` **không tương đương** `active and (admin or owner)`.
4. Nêu điều gì sẽ xảy ra nếu quyền admin được lấy từ trường `is_admin` do trình duyệt gửi.

**Gợi ý:** trường hợp admin True, active False, owner False phân biệt hai cách nhóm. Quyền từ trình duyệt là dữ liệu chưa đáng tin; cần lấy từ nguồn/tầng xác thực quyền đáng tin và kiểm tra phía máy chủ.

## 17. Tự kiểm tra kiến thức nền tảng

**Câu 1.** Kéo theo \(P\to Q\) sai trong trường hợp nào?  
**Đáp án:** P đúng và Q sai. Khi P sai, kéo theo vật chất là đúng theo định nghĩa bảng chân trị.

**Câu 2.** Vì sao `if x:` không đồng nghĩa `if x is True:` trong Python?  
**Đáp án:** `if x:` dùng truthiness của nhiều kiểu; `x is True` chỉ đúng khi x là đúng đối tượng Boolean `True`.

**Câu 3.** `False and dangerous_call()` có gọi hàm phía sau không?  
**Đáp án:** Không, vì `and` đoản mạch. Với điều kiện trong ngôn ngữ khác, cần xem ngữ nghĩa toán tử tương ứng.

**Câu 4.** De Morgan có còn đúng khi `P` có giá trị UNKNOWN trong logic SQL không?  
**Đáp án:** Với toán tử chân lý AND/OR/NOT ba giá trị phổ biến của SQL, De Morgan vẫn đúng; nhưng luật loại trừ trung gian `P OR NOT P` không luôn TRUE khi P là UNKNOWN.

**Câu 5.** Vì sao `all([])` trả True?  
**Đáp án:** Không có phần tử phản ví dụ, phù hợp lượng từ phổ quát trên tập rỗng. Nếu nghiệp vụ yêu cầu tồn tại dữ liệu, cần thêm điều kiện không rỗng.

**Câu 6.** Khi so sánh hai chuỗi trông giống nhau nhưng khác biểu diễn Unicode, `==` có nhất thiết True không?  
**Đáp án:** Không. Cần quy tắc chuẩn hóa và so sánh phù hợp nếu mục đích là so theo ý nghĩa văn bản.

**Câu 7.** `not (x <= 5)` và `x > 5` có bằng nhau khi x là NaN không?  
**Đáp án:** Không, theo so sánh dấu phẩy động Python thường dùng.

**Câu 8.** Tại sao `WHERE score != 5` không chọn những hàng có `score = NULL`?  
**Đáp án:** Phép so sánh `NULL != 5` có giá trị UNKNOWN, và `WHERE` chỉ chọn TRUE.

**Câu 9.** Vì sao một điều kiện `remaining > 0` đúng vẫn có thể dẫn tới bán quá số vé?  
**Đáp án:** Hai thao tác cùng đọc trạng thái cũ; kiểm tra và cập nhật thiếu tính nguyên tử. Cần cơ chế đồng thời/giao dịch và ràng buộc phù hợp.

**Câu 10.** Khi nào phép hoán đổi `P and Q` thành `Q and P` an toàn về hành vi trong Python?  
**Đáp án:** Khi bảo đảm các biểu thức trả Boolean thuần, luôn được định nghĩa/hoàn tất và không có tác dụng phụ hay phụ thuộc thứ tự cần quan sát. Chỉ cùng bảng chân trị là chưa đủ.

## 18. Kết luận: logic cho tiêu chí đúng, ngôn ngữ lập trình quyết định cách đánh giá

**Logic mệnh đề** cung cấp cách diễn đạt rành mạch về chân lý, quan hệ kéo theo, điều kiện cần/đủ, lượng từ và phép biến đổi. Khi đưa logic vào chương trình, ta cần bổ sung **ngữ nghĩa của ngôn ngữ**: kiểu dữ liệu, truthiness, thứ tự đánh giá, đoản mạch, ngoại lệ, tác dụng phụ và cách so sánh.

Đối với dữ liệu thực tế, logic còn phải gắn với **miền giá trị**: số dấu phẩy động có NaN, trường tùy chọn có `None`, SQL có `NULL/UNKNOWN`, chuỗi có quy tắc Unicode và dữ liệu đầu vào có thể chưa đáng tin. Đối với hệ thống nhiều tiến trình, kết quả điều kiện chỉ phản ánh một thời điểm; để giữ bất biến nghiệp vụ còn cần giao dịch, đồng bộ và kiểm soát lỗi.

Khi viết bất kỳ điều kiện quan trọng nào, hãy lần lượt trả lời: **(1)** chính sách muốn khẳng định điều gì, **(2)** các biến được định nghĩa và lấy từ nguồn nào, **(3)** biểu thức sẽ được đánh giá theo thứ tự và quy tắc nào, **(4)** có trường hợp thiếu/sai/biên/đồng thời không, và **(5)** làm thế nào kiểm chứng kết quả. Cách tiếp cận ấy nối **logic và suy luận** với **tư duy tính toán, thuật toán, cấu trúc dữ liệu, độ phức tạp, hệ điều hành, mạng và cơ sở dữ liệu** — những nền tảng cần thiết để chương trình vừa chạy được vừa đúng với yêu cầu.
